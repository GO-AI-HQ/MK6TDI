from datetime import date, timedelta
import pytest
from fastapi.testclient import TestClient
from mechanic.api import app
from mechanic import costing, maintenance, vehicle, procurement
from mechanic.clock import local_date

TODAY = local_date()
VIN = "3VWLL7AJ0DM000001"  # synthetic fixture
AUTH = ("mechanic", "synthetic-cost-password")


def profile():
    rows = [{"id": 1, "date": TODAY.isoformat(), "kind": "vehicle", "confidence": "confirmed", "notes": "{}",
             "vehicle_profile": vehicle.VehicleProfile(vin=VIN, engine_code="CJAA", transmission="DQ250",
                 pricing_zip="12345", goal_start_mileage=242000).model_dump()}]
    v = vehicle.identity(rows, {"controller_identities": {}})
    v["current_mileage"] = 242000
    return v


def quote(source_id="cascade-luk", **changes):
    values = dict(source_id=source_id, observed_on=TODAY, destination_zip="12345", reference="Synthetic written quote",
                  basis="written supplier quote", valid_until=TODAY + timedelta(days=7), unit_price_cents=40000,
                  shipping_cents=1000, tax_cents=3000, fees_cents=0, core_deposit_cents=0,
                  zero_costs_confirmed=True, parts_warranty="Synthetic twelve-month parts warranty", availability="in stock")
    values.update(changes)
    item = next(s for s in procurement.SOURCES if s["id"] == source_id)
    offer = procurement.base_offer(item)
    return costing.freeze(costing.CostQuoteInput(**values), offer, profile())


def row(q, ident):
    return {"id": ident, "date": q.observed_on.isoformat(), "kind": "costquote", "confidence": "confirmed", "cost_quote": q.model_dump(mode="json")}


def service(ident="dsg_service", mileage=200000, quality="documented", **changes):
    values = dict(item=ident, completed_on=TODAY - timedelta(days=100), mileage=mileage,
                  evidence_quality=quality, reference="Synthetic service invoice", vehicle_key=profile()["vehicle_key"])
    values.update(changes)
    event = maintenance.ServiceEvent(**values)
    return {"id": 10, "date": event.completed_on.isoformat(), "title": ident, "kind": "maintenance",
            "confidence": "confirmed" if quality == "documented" else "provisional", "mileage": mileage,
            "service_event": event.model_dump(mode="json")}


def test_unknown_costs_cannot_become_free_and_core_is_upfront():
    q = quote(shipping_cents=None)
    t = costing.totals(q)
    assert t["cash_due_cents"] is None and t["known_subtotal_cents"] == 43000
    assert t["missing_components"] == ["Shipping"]
    q = quote(core_deposit_cents=20000, potential_core_refund_cents=15000)
    t = costing.totals(q)
    assert t["cash_due_cents"] == 64000 and t["conditional_net_cents"] == 49000
    assert costing.totals(quote(core_deposit_cents=20000))["conditional_net_cents"] is None


def test_blank_item_price_is_not_silently_refilled_from_catalog():
    payload = costing.CostQuoteInput(source_id="cascade-luk", observed_on=TODAY, destination_zip="12345", reference="Synthetic partial quote")
    offer = {**procurement.base_offer(procurement.SOURCES[0]), "live": True, "item_price_cents": 44998, "retrieved_at": TODAY.isoformat()}
    q = costing.freeze(payload, offer, profile())
    t = costing.totals(q)
    assert q.unit_price_cents is None and t["cash_due_cents"] is None and t["known_component_count"] == 0


@pytest.mark.parametrize("changes", [
    {"zero_costs_confirmed": False}, {"unit_price_cents": True}, {"shipping_cents": 1.5},
    {"potential_core_refund_cents": 1}, {"quantity": 0}, {"destination_zip": "bad"},
    {"observed_on": TODAY + timedelta(days=1)}, {"valid_until": TODAY - timedelta(days=1)},
    {"scope": "installed repair"}, {"labor_cents": 1000}, {"unit_price_cents": 100000000, "quantity": 99},
])
def test_reject_inconsistent_quote_inputs(changes):
    with pytest.raises(ValueError):
        quote(**changes)


def test_higher_item_price_can_have_lower_delivered_total():
    cheap_item = quote("cascade-luk", unit_price_cents=35000, shipping_cents=10000)
    dear_item = quote("teamvehicle-luk", unit_price_cents=40000, shipping_cents=1000)
    result = costing.compare([row(cheap_item, 1), row(dear_item, 2)], profile(), "dmf", TODAY)
    group = result["comparisons"][0]
    assert group["lowest_complete_quote_id"] == 2
    assert group["cash_spread_cents"] == 4000
    assert group["ready_quote_id"] is None  # neither has supplier/VIN evidence


def test_expiry_destination_scope_and_superseded_observations_do_not_mix():
    current = quote()
    old = quote(unit_price_cents=10000, observed_on=TODAY - timedelta(days=2), valid_until=TODAY - timedelta(days=1))
    other_zip = quote("teamvehicle-luk", destination_zip="54321", unit_price_cents=10000)
    installed = quote("idparts-sachs", scope="installed repair", shop="Synthetic shop", hardware_cents=2000, consumables_cents=3000, labor_cents=80000)
    result = costing.compare([row(old, 1), row(current, 2), row(other_zip, 3), row(installed, 4)], profile(), "dmf", TODAY)
    assert next(q for q in result["quotes"] if q["record_id"] == 1)["superseded"]
    assert len(result["comparisons"]) == 3
    zip_group = next(g for g in result["comparisons"] if g["destination_zip"] == "54321")
    assert zip_group["lowest_complete_quote_id"] is None
    shop_group = next(g for g in result["comparisons"] if g["scope"] == "installed repair")
    assert shop_group["quote_ids"] == [4]


def test_checkout_observation_cannot_claim_a_future_guarantee():
    q = quote(basis="checkout observation", observed_on=TODAY - timedelta(days=1), valid_until=TODAY + timedelta(days=7))
    result = costing.compare([row(q, 1)], profile(), "dmf", TODAY)
    assert not result["quotes"][0]["current"]


def test_installed_review_requires_fitment_oe_reference_diagnosis_and_warranty():
    q = quote(scope="installed repair", shop="Synthetic shop", hardware_cents=2000, consumables_cents=3000, labor_cents=80000)
    evidence = {"source_id": q.source_id, "part_number": q.part_number, "vehicle_key": profile()["vehicle_key"], "reference": "Synthetic VIN confirmation", "oe_reference": "03L105266DC"}
    import json
    fit = {"id": 3, "date": TODAY.isoformat(), "kind": "fitment", "confidence": "confirmed", "notes": json.dumps(evidence)}
    result = costing.compare([row(q, 1), fit], profile(), "dmf", TODAY)
    assert not result["quotes"][0]["ready_for_review"]
    q = q.model_copy(update={"labor_warranty": "Synthetic labor warranty", "diagnosis_reference": "Synthetic shop inspection finding"})
    result = costing.compare([row(q, 2), fit], profile(), "dmf", TODAY)
    assert result["comparisons"][0]["ready_quote_id"] == 2


def test_reported_or_missing_history_never_creates_an_overdue_service():
    plan = maintenance.roadmap([service(quality="reported")], profile(), {"components": []}, TODAY)
    dsg = next(i for i in plan["items"] if i["id"] == "dsg_service")
    assert dsg["status"] == "history needed" and dsg["due_mileage"] is None
    assert plan["milestones"] == []


def test_documented_anchors_projections_belt_and_fixed_target():
    plan = maintenance.roadmap([service(), service("timing_belt", mileage=130000)], profile(), {"components": []}, TODAY)
    dsg = next(i for i in plan["items"] if i["id"] == "dsg_service")
    belt = next(i for i in plan["items"] if i["id"] == "timing_belt")
    assert dsg["due_mileage"] == 240000 and dsg["status"] == "due for review"
    assert belt["status"] == "confirm interval" and belt["due_mileage"] is None
    assert plan["target_mileage"] == 492000
    changed = {**profile(), "current_mileage": 250000}
    assert maintenance.roadmap([], changed, {"components": []}, TODAY)["target_mileage"] == 492000


def test_dpf_replacement_and_inspection_have_distinct_intervals_and_calendar_is_safe():
    replaced = maintenance.roadmap([service("dpf_replacement", mileage=200000)], profile(), {"components": []}, TODAY)
    inspected = maintenance.roadmap([service("dpf_check", mileage=200000)], profile(), {"components": []}, TODAY)
    assert next(i for i in replaced["items"] if i["id"] == "dpf_check")["due_mileage"] == 320000
    assert next(i for i in inspected["items"] if i["id"] == "dpf_check")["due_mileage"] == 220000
    assert maintenance.add_months(date(2024, 2, 29), 24) == date(2026, 2, 28)


def test_mileage_conflict_and_explicit_next_instruction():
    plan = maintenance.roadmap([service(mileage=250000)], profile(), {"components": []}, TODAY)
    assert next(i for i in plan["items"] if i["id"] == "dsg_service")["status"] == "mileage conflict"
    plan = maintenance.roadmap([service("timing_belt", mileage=130000, next_due_mileage=260000, next_due_reference="Synthetic shop instruction")], profile(), {"components": []}, TODAY)
    assert next(i for i in plan["items"] if i["id"] == "timing_belt")["due_mileage"] == 260000
    assert [m["mileage"] for m in plan["milestones"] if m["item"] == "timing_belt"] == [260000]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD", AUTH[1])
    monkeypatch.setenv("MECHANIC_DB", str(tmp_path / "cost.db"))
    monkeypatch.delenv("MECHANIC_BUCKET", raising=False)
    async def decode(profile): return {"status": "basic identity matched"}
    monkeypatch.setattr(vehicle, "decode_identity", decode)
    return TestClient(app)


def test_owner_quote_service_deduplication_and_read_token_boundaries(client, monkeypatch):
    body = vehicle.VehicleProfile(vin=VIN, engine_code="CJAA", transmission="DQ250", pricing_zip="12345", goal_start_mileage=242000).model_dump(mode="json")
    assert client.put("/api/vehicle", json=body, auth=AUTH).status_code == 200
    payload = costing.CostQuoteInput(source_id="cascade-luk", observed_on=TODAY, destination_zip="12345", reference="Synthetic partial observation").model_dump(mode="json")
    assert client.post("/api/procurement/quotes", json=payload).status_code == 401
    assert client.post("/api/procurement/quotes", json=payload, auth=AUTH, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    response = client.post("/api/procurement/quotes", json=payload, auth=AUTH)
    assert response.status_code == 201 and response.json()["cost_comparison"]["quotes"][0]["cash_due_cents"] is None
    assert client.post("/api/procurement/quotes", json=payload, auth=AUTH).json()["duplicate"]
    event = maintenance.ServiceInput(item="dsg_service", completed_on=TODAY, mileage=240000, reference="Synthetic invoice", evidence_quality="documented").model_dump(mode="json")
    assert client.post("/api/maintenance/services", json=event, auth=AUTH).status_code == 201
    assert client.post("/api/maintenance/services", json=event, auth=AUTH).json()["duplicate"]
    token = "synthetic-cost-read-token-" * 3
    monkeypatch.setenv("MECHANIC_READ_TOKEN", token)
    headers = {"X-Mechanic-Read-Token": token}
    assert client.get("/api/maintenance/roadmap", headers=headers).status_code == 200
    assert client.post("/api/maintenance/services", json=event, headers=headers).status_code == 401
    assert client.post("/api/procurement/quotes", json=payload, headers=headers).status_code == 401
    assert client.get("/workbench.js").status_code == 401


def test_zip_and_goal_changes_do_not_invalidate_physical_fitment():
    rows = [{"id": 1, "date": TODAY.isoformat(), "kind": "vehicle", "confidence": "confirmed", "notes": "{}", "vehicle_profile": vehicle.VehicleProfile(vin=VIN, engine_code="CJAA", transmission="DQ250").model_dump()}]
    old = vehicle.identity(rows, {"controller_identities": {}})["vehicle_key"]
    rows[0]["vehicle_profile"].update(pricing_zip="12345", goal_start_mileage=242000, additional_miles_goal=300000)
    assert vehicle.identity(rows, {"controller_identities": {}})["vehicle_key"] == old

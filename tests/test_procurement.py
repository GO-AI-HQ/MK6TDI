import asyncio
import json
from datetime import datetime, timezone, timedelta
import httpx
import pytest
from fastapi.testclient import TestClient
from mechanic.api import app
from mechanic import procurement as p, vehicle

AUTH = ("mechanic", "synthetic-procurement-password")
VIN = "3VWLL7AJ0DM000001"  # synthetic fixture, never a customer VIN
NOW = datetime(2026, 12, 18, 16, tzinfo=timezone.utc)


def document(item=None, **changes):
    item = item or p.SOURCES[0]
    product = {"@type": "Product", "name": "Synthetic DSG dual-mass flywheel", "sku": item["part_number"],
               "brand": {"name": item["brand"]}, "url": item["url"],
               "image": "https://cascadegerman.com/wp-content/uploads/synthetic.jpg",
               "offers": [{"@type": "Offer", "price": "449.98", "priceCurrency": "USD",
                           "availability": "https://schema.org/InStock", "priceValidUntil": "2027-12-31"}]}
    product.update(changes)
    return '<script type="application/ld+json">' + json.dumps({"@graph": [product]}) + '</script>'


def diagnostic(version="1"):
    return {"controller_identities": {
        "01": {"module": "01", "confidence": "confirmed", "software_number": "03L997030TEST", "software_version": version, "hardware_number": "TEST", "hardware_version": "1"},
        "02": {"module": "02", "confidence": "confirmed", "software_number": "TEST", "software_version": "1", "hardware_number": "02ETEST", "hardware_version": "1"}}, "components": []}


def profile_rows(vin=VIN):
    model = vehicle.VehicleProfile(vin=vin, engine_code="CJAA", transmission="DQ250")
    return [{"id": 1, "date": "2026-12-18", "kind": "vehicle", "confidence": "confirmed", "notes": "{}", "vehicle_profile": model.model_dump()}]


def test_exact_live_price_image_and_unknown_delivered_cost():
    offer = p.parse_offer(document(), p.SOURCES[0], NOW)
    assert offer["item_price_cents"] == 44998 and offer["currency"] == "USD"
    assert offer["availability"] == "in stock"
    assert offer["image_url"].startswith("https://cascadegerman.com/")
    assert all(offer[k] is None for k in ("shipping_cents", "tax_cents", "core_cents", "delivered_total_cents"))


@pytest.mark.parametrize("value", ["[Economy]", "from 99.00", "$99.00", "NaN", "-3", True, "1,234.56", "0", "9.999"])
def test_reject_ambiguous_prices(value):
    assert p.cents(value) is None


def test_reject_related_products_currency_variants_and_expiry():
    item = p.SOURCES[0]
    for html in [document(sku="WRONG", name="Other part"), document(url="https://cascadegerman.com/product/different/"),
                 document(offers=[{"@type": "Offer", "price": "30", "priceCurrency": "CAD"}]),
                 document(offers=[{"@type": "Offer", "price": "30", "priceCurrency": "USD", "priceValidUntil": "2020-01-01"}]),
                 document(offers=[{"@type": "Offer", "price": v, "priceCurrency": "USD"} for v in ("30", "40")]),
                 document(brand={"name": "Unreviewed brand"}), document(name="Manual transmission solid flywheel")]:
        assert p.parse_offer(html, item, NOW)["item_price_cents"] is None
    assert p.parse_offer(document(image="https://attacker.invalid/pixel"), item, NOW)["image_url"] is None


def test_description_cross_references_cannot_override_actual_part_or_variant():
    item = p.SOURCES[0]
    html = document(sku="DMF181", description="Also compare DMF126 and 03L105266DC")
    assert p.parse_offer(html, item, NOW)["item_price_cents"] is None
    html = document(offers=[{"@type": "Offer", "sku": "DMF181", "price": "100", "priceCurrency": "USD"}])
    assert p.parse_offer(html, item, NOW)["item_price_cents"] is None


def test_list_price_never_becomes_the_current_offer():
    item = p.SOURCES[0]
    offers = [{"@type": "Offer", "priceSpecification": [
        {"price": "900", "priceCurrency": "USD", "priceType": "https://schema.org/ListPrice"},
        {"price": "400", "priceCurrency": "USD"}]}]
    assert p.parse_offer(document(offers=offers), item, NOW)["item_price_cents"] == 40000


def test_exact_manufacturer_alias_and_second_live_offer():
    item = next(s for s in p.SOURCES if s["id"] == "teamvehicle-luk")
    offers = [{"@type": "Offer", "price": 376.37, "priceCurrency": "USD", "availability": "https://schema.org/InStock"}]
    row = p.parse_offer(document(item, brand={"name": "LUK AUTOMOTIVE SYSTEMS"}, offers=offers), item, NOW)
    assert row["item_price_cents"] == 37637
    assert p.parse_offer(document(item, brand={"name": "LUK LOOKALIKE"}), item, NOW)["item_price_cents"] is None


def test_stale_prices_and_unavailable_stock_never_win():
    rows = profile_rows()
    v = vehicle.identity(rows, diagnostic())
    offer = p.parse_offer(document(), p.SOURCES[0], NOW)
    snapshot = {"id": 2, "kind": "catalog", "confidence": "confirmed", "notes": json.dumps({"schema_version": 1, "family": "dmf", "retrieved_at": NOW.isoformat(), "offers": [offer]})}
    current = p.catalog([snapshot, *rows], v, diagnostic(), now=NOW)
    assert current["recommendation"]["source_id"] == "cascade-luk"
    assert current["recommendation"]["purchase_ready"] is False
    old = p.catalog([snapshot, *rows], v, diagnostic(), now=NOW + timedelta(minutes=16))
    assert old["recommendation"]["source_id"] is None
    assert old["offers"][0]["item_price_cents"] == 44998 and not old["offers"][0]["live"]
    offer["availability"] = "out of stock"
    snapshot["notes"] = json.dumps({"schema_version": 1, "family": "dmf", "offers": [offer]})
    assert p.catalog([snapshot, *rows], v, diagnostic(), now=NOW)["recommendation"]["source_id"] is None


def test_confirmation_is_tied_to_vin_part_source_and_controller_revision():
    rows = profile_rows()
    v = vehicle.identity(rows, diagnostic())
    evidence = {"source_id": "cascade-luk", "part_number": "DMF126", "vehicle_key": v["vehicle_key"], "reference": "Synthetic supplier confirmation"}
    rows.append({"id": 2, "kind": "fitment", "confidence": "confirmed", "date": "2026-12-18", "notes": json.dumps(evidence)})
    assert vehicle.fitment_confirmed(rows, v, "cascade-luk", "DMF126")
    assert vehicle.fitment_confirmed(rows, v, "other-supplier", "DMF126") is None
    assert vehicle.fitment_confirmed(rows, v, "cascade-luk", "OTHER") is None
    changed = vehicle.identity(rows, diagnostic(version="2"))
    assert vehicle.fitment_confirmed(rows, changed, "cascade-luk", "DMF126") is None
    different_vin = vehicle.identity(profile_rows("3VWLL7AJ0DM000002"), diagnostic())
    assert vehicle.fitment_confirmed(rows, different_vin, "cascade-luk", "DMF126") is None


def test_application_conflict_excludes_every_offer():
    rows = profile_rows()
    rows[0]["vehicle_profile"]["transmission"] = "MANUAL"
    v = vehicle.identity(rows, diagnostic())
    assert not v["catalog_supported"] and v["conflicts"]
    assert p.catalog(rows, v, diagnostic(), now=NOW)["offers"] == []


def test_different_scan_vin_blocks_application_and_goal_does_not_change_fitment_key():
    rows = profile_rows()
    original = vehicle.identity(rows, diagnostic())
    rows[0]["vehicle_profile"]["additional_miles_goal"] = 200000
    assert vehicle.identity(rows, diagnostic())["vehicle_key"] == original["vehicle_key"]
    rows.append({"id": 4, "date": "2026-01-01", "kind": "scan", "confidence": "confirmed", "notes": "VIN: 3VWLL7AJ0DM000002"})
    assert not vehicle.identity(rows, diagnostic())["catalog_supported"]


def test_redirects_cannot_leave_reviewed_supplier(monkeypatch):
    original = httpx.AsyncClient
    calls = []
    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://169.254.169.254/computeMetadata/v1/"})
    monkeypatch.setattr(p.httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    with pytest.raises(ValueError, match="redirect"):
        asyncio.run(p.fetch_html(p.SOURCES[0]))
    assert calls == [p.SOURCES[0]["url"]]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD", AUTH[1])
    monkeypatch.setenv("MECHANIC_DB", str(tmp_path / "catalog.db"))
    monkeypatch.delenv("MECHANIC_BUCKET", raising=False)
    async def decode(profile):
        return {"status": "basic identity matched", "source": "https://vpic.nhtsa.dot.gov/"}
    monkeypatch.setattr(vehicle, "decode_identity", decode)
    return TestClient(app)


def test_owner_only_refresh_and_private_profile_flow(client, monkeypatch):
    calls = []
    async def fake_fetch(item):
        calls.append(item["url"])
        return document(item)
    monkeypatch.setattr(p, "fetch_html", fake_fetch)
    profile = {"vin": VIN, "engine_code": "CJAA", "transmission": "DQ250"}
    assert client.put("/api/vehicle", json=profile).status_code == 401
    assert client.put("/api/vehicle", auth=AUTH, json=profile, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    response = client.put("/api/vehicle", auth=AUTH, json=profile)
    assert response.status_code == 200 and response.json()["vin"] == VIN
    count_before = len(client.get("/api/records", auth=AUTH).json())
    assert client.put("/api/vehicle", auth=AUTH, json=profile).status_code == 200
    assert len(client.get("/api/records", auth=AUTH).json()) == count_before
    assert client.post("/api/procurement/refresh", json={"family": "dmf"}).status_code == 401
    result = client.post("/api/procurement/refresh", auth=AUTH, json={"family": "dmf"})
    assert result.status_code == 200 and len(result.json()["offers"]) == 5
    assert calls and all(VIN not in url for url in calls)
    count = len(calls)
    assert client.post("/api/procurement/refresh", auth=AUTH, json={"family": "dmf"}).json()["cache_used"]
    assert len(calls) == count
    assert client.get("/api/procurement?family=invalid", auth=AUTH).status_code == 422
    assert client.post("/api/records", auth=AUTH, json={"kind": "catalog", "date": "2026-12-18", "title": "Forged live offer", "notes": "{}"}).status_code == 422
    confirmation = {"source_id": "cascade-luk", "reference": "Synthetic supplier written confirmation", "confirmation_date": "2026-01-01"}
    confirmed = client.post("/api/procurement/fitment", auth=AUTH, json=confirmation)
    assert confirmed.status_code == 200
    row = next(o for o in confirmed.json()["offers"] if o["source_id"] == "cascade-luk")
    assert row["fitment"] == "supplier confirmation recorded"
    token = "synthetic-procurement-read-token-" * 2
    monkeypatch.setenv("MECHANIC_READ_TOKEN", token)
    headers = {"X-Mechanic-Read-Token": token}
    assert client.get("/api/procurement", headers=headers).status_code == 200
    assert client.post("/api/procurement/refresh", headers=headers, json={"family": "dmf"}).status_code == 401
    assert client.post("/api/procurement/fitment", headers=headers, json=confirmation).status_code == 401
    assert client.get("/catalog.js").status_code == 401


def test_blocked_supplier_does_not_poison_other_live_offers(monkeypatch):
    async def fake(item):
        if item["id"] != "cascade-luk":
            raise RuntimeError("Synthetic secret in provider exception")
        return document(item)
    monkeypatch.setattr(p, "fetch_html", fake)
    data = asyncio.run(p.refresh("dmf"))
    assert sum(o["item_price_cents"] is not None for o in data["offers"]) == 1
    assert "Synthetic secret" not in json.dumps(data)

from mechanic import maintenance, vehicle
from deployment.jarvis_decision import compact_decision


def test_reported_legacy_work_survives_jarvis_without_inventing_service_anchor():
    profile = vehicle.VehicleProfile(engine_code="CJAA", transmission="DQ250", goal_start_mileage=200000).model_dump()
    profile.update(vehicle_key="a" * 64, catalog_supported=True, current_mileage=240000)
    rows = [{"id": 1, "kind": "maintenance", "date": "2026-01-01", "title": "Owner report: timing belt and water pump",
             "notes": "Owner reported replacement. Actual service date and mileage are unknown; ledger date is retrospective.",
             "mileage": 230000, "confidence": "provisional"},
            {"id": 2, "kind": "maintenance", "date": "2026-01-02", "title": "Invalid synthetic entry", "notes": "Do not use", "confidence": "invalid"}]
    plan = maintenance.roadmap(rows, profile, {"components": [], "controller_identities": {}})
    assert plan["history_summary"] == {"structured_entry_count": 0, "unclassified_entry_count": 1, "documented_anchor_count": 0}
    assert plan["unclassified_history"][0]["used_as_service_anchor"] is False
    assert plan["unclassified_history"][0]["vehicle_binding"] == "not recorded"
    belt = next(i for i in plan["items"] if i["id"] == "timing_belt")
    assert belt["last_documented"] is None and belt["due_mileage"] is None and belt["due_date"] is None
    assert "Owner reported replacement" in plan["projection_note"]
    assert "Invalid synthetic" not in plan["projection_note"]
    brief = compact_decision({"maintenance": plan})
    assert brief["maintenance"]["history_count"] == 0
    assert "timing belt and water pump" in brief["maintenance"]["projection_note"]
    assert "not verified completion anchors" in brief["maintenance"]["projection_note"]


def test_legacy_history_summary_is_bounded_without_losing_total_count():
    profile = vehicle.VehicleProfile(engine_code="CJAA", transmission="DQ250").model_dump()
    profile.update(vehicle_key="b" * 64, catalog_supported=True, current_mileage=None)
    rows = [{"id": n, "kind": "maintenance", "date": "2026-01-01", "title": "T" * 500, "notes": "N" * 5000, "confidence": "unverified"} for n in range(20)]
    plan = maintenance.roadmap(rows, profile, {"components": []})
    assert plan["history_summary"]["unclassified_entry_count"] == 20
    assert len(plan["projection_note"]) < 4200
    assert "Additional legacy entries" in plan["projection_note"]

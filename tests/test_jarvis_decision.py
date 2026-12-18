import json
from copy import deepcopy
from deployment.jarvis_decision import attach_decision, compact_decision
from deployment.patch_jarvis_bridge import patch
import pytest


def test_jarvis_preserves_unknown_costs_freshness_and_actual_runtime_mode():
    source = {"schema_version": 1, "parts": [{"family": "dmf", "offers": [{"supplier": "Synthetic", "item_price_cents": 40000, "currency": "USD", "live": False, "stale": True, "retrieved_at": "2026-01-01T00:00:00+00:00", "fitment": "VIN confirmation needed"}]}],
        "complete_costs": {"dmf": {"quotes": [{"record_id": 1, "current_vehicle": True, "cash_due_cents": None, "known_subtotal_cents": 40000, "missing_components": ["Shipping", "Tax"], "ready_for_review": False, "review_gates": ["VIN confirmation needed"]}]}},
        "maintenance": {"items": [{"label": "Timing belt", "status": "history needed", "due_mileage": None}]},
        "integrations": {"repositories": [{"name": "obd2-mcp", "runtime": "operational — simulator verified", "upstream_code_executed": True}]}}
    original = deepcopy(source)
    result = attach_decision({"chart_count": 7, "components": []}, source)
    brief = result["decision_brief"]
    assert result["chart_count"] == 7
    assert brief["parts"][0]["offers"][0]["stale"]
    assert brief["costs"][0]["quotes"][0]["cash_due_cents"] is None
    assert brief["costs"][0]["quotes"][0]["missing_components"] == ["Shipping", "Tax"]
    assert brief["maintenance"]["items"][0]["status"] == "history needed"
    assert "simulator" in brief["integrations"][0]["runtime"]
    assert source == original


def test_jarvis_large_quote_history_keeps_counts_and_marks_omissions():
    quote = {"current_vehicle": True, "scope": "installed repair", "shop": "S" * 100, "review_gates": ["Missing evidence " * 30] * 8}
    source = {"parts": [], "complete_costs": {str(i): {"quotes": [quote] * 20} for i in range(4)}}
    brief = compact_decision(source)
    assert all(c["recorded_quote_count"] == 20 for c in brief["costs"])
    assert "presentation_note" in brief
    assert len(json.dumps(brief).encode()) < 18000


def test_jarvis_overlay_refuses_uninspected_private_source(tmp_path):
    (tmp_path / "server.py").write_text("different source")
    (tmp_path / "mechanic_bridge.py").write_text("different source")
    with pytest.raises(ValueError, match="source changed"):
        patch(tmp_path)
    assert (tmp_path / "server.py").read_text() == "different source"

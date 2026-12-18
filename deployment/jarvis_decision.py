"""Bounded presentation of MECHANIC evidence for the existing JARVIS bridge."""
import copy
import json


def pick(row, keys):
    return {k: row.get(k) for k in keys}


def compact_decision(source):
    if not isinstance(source, dict):
        return {"status": "decision brief unavailable"}
    result = {"schema_version": source.get("schema_version"), "vehicle": source.get("vehicle"), "parts": [], "costs": [], "integrations": []}
    for family in source.get("parts", [])[:4]:
        offers = family.get("offers", [])
        result["parts"].append({"family": family.get("family"), "recommendation": family.get("recommendation"), "offer_count": len(offers),
            "offers": [pick(o, ("supplier", "brand", "part_number", "tier", "condition", "item_price_cents", "currency", "price_status", "live", "stale", "retrieved_at", "availability", "fitment", "url", "image_url")) for o in offers[:5]]})
    for family, costs in list(source.get("complete_costs", {}).items())[:4]:
        quotes = costs.get("quotes", [])
        active = [q for q in quotes if not q.get("superseded") and q.get("current_vehicle")]
        result["costs"].append({"family": family, "recorded_quote_count": len(quotes), "active_quote_count": len(active),
            "quotes": [pick(q, ("record_id", "supplier", "shop", "scope", "quantity", "condition", "observed_on", "comparison_until", "current", "current_destination", "cash_due_cents", "known_subtotal_cents", "conditional_net_cents", "missing_components", "ready_for_review", "review_gates")) for q in active[:4]],
            "policy": costs.get("policy")})
    care = source.get("maintenance", {})
    result["maintenance"] = {**pick(care, ("current_mileage", "baseline_mileage", "target_mileage", "additional_miles_goal", "projection_note", "source")),
        "items": [pick(i, ("label", "status", "basis", "due_mileage", "due_date", "miles_remaining", "note", "source")) for i in care.get("items", [])[:8]],
        "history_count": len(care.get("history", []))}
    for row in source.get("integrations", {}).get("repositories", [])[:10]:
        result["integrations"].append(pick(row, ("name", "runtime", "dependency", "upstream_code_executed")))
    result["rockauto"] = pick(source.get("rockauto", {}), ("status", "last_checked_at", "last_success_at", "price_status"))
    result["rules"] = source.get("rules")
    # Omitted details are explicit; never cut JSON or turn absent costs into zero.
    if len(json.dumps(result, ensure_ascii=False).encode()) > 18000:
        for family in result["parts"]:
            family["offers"] = family["offers"][:2]
            for offer in family["offers"]:
                offer["image_available"] = bool(offer.pop("image_url", None))
        for family in result["costs"]:
            family["quotes"] = family["quotes"][:2]
        result["presentation_note"] = "Some offers and quote details are omitted for context size; open MECHANIC for the full comparison. Counts refer to all stored observations."
    if len(json.dumps(result, ensure_ascii=False).encode()) > 18000:
        for family in result["parts"]: family["offers"] = []
        for family in result["costs"]: family["quotes"] = []
        result["presentation_note"] = "Offer and quote details exceed this context limit. Open MECHANIC; absence here does not mean no offers or no quotes."
    return result


def attach_decision(diagnostics, source):
    result = copy.deepcopy(diagnostics)
    result["decision_brief"] = compact_decision(source)
    # Reserve space below the bridge's existing 32 KB question/evidence ceiling.
    if len(json.dumps(result, ensure_ascii=False).encode()) > 27000:
        for group in result.get("components", []):
            evidence = group.get("evidence", [])
            group["evidence_count"] = len(evidence)
            group["evidence"] = evidence[:2]
        result["presentation_note"] = "Diagnostic evidence rows reduced for context size; open MECHANIC for all records."
    if len(json.dumps(result, ensure_ascii=False).encode()) > 27000:
        raise ValueError("MECHANIC context exceeds bounded presentation")
    return result

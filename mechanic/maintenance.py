"""Documented-service anchors and explicitly labelled long-horizon projections."""
import calendar
from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from mechanic import repair
from mechanic.clock import local_date

SOURCE = "https://pics.tdiclub.com/data/516/2013_Jetta_TDI.pdf"
# Original summaries of the factory table, not a copied maintenance document.
SERVICES = {
    "engine_oil": {"label": "Engine oil and filter", "miles": 10000, "months": None, "page": 1},
    "dsg_service": {"label": "DSG fluid and filter", "miles": 40000, "months": None, "page": 3},
    "fuel_filter": {"label": "Fuel filter", "miles": 20000, "months": None, "page": 2},
    "cabin_filter": {"label": "Cabin filter", "miles": 20000, "months": 24, "page": 1},
    "air_filter": {"label": "Engine air filter", "miles": 60000, "months": 72, "page": 1},
    "brake_fluid": {"label": "Brake fluid", "miles": None, "months": 24, "page": 3},
    "timing_belt": {"label": "Timing belt", "miles": None, "months": None, "first_miles": 130000, "page": 2},
    "dpf_check": {"label": "DPF condition / ash check", "miles": 20000, "months": None, "page": 1},
}


class ServiceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    item: Literal["engine_oil", "dsg_service", "fuel_filter", "cabin_filter", "air_filter", "brake_fluid", "timing_belt", "dpf_check", "dpf_replacement"]
    completed_on: date
    mileage: int | None = Field(default=None, strict=True, ge=0, le=2000000)
    evidence_quality: Literal["documented", "reported"] = "reported"
    reference: str = Field(min_length=5, max_length=500)
    notes: str = Field(default="", max_length=1000)
    next_due_mileage: int | None = Field(default=None, strict=True, ge=0, le=3000000)
    next_due_date: date | None = None
    next_due_reference: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.completed_on > local_date():
            raise ValueError("Completed service cannot be future-dated")
        if self.next_due_date is not None and self.next_due_date <= self.completed_on:
            raise ValueError("Next service date must follow completion")
        if self.next_due_mileage is not None and self.mileage is not None and self.next_due_mileage <= self.mileage:
            raise ValueError("Next mileage must follow the completed service mileage")
        if (self.next_due_date is not None or self.next_due_mileage is not None) and len(self.next_due_reference) < 5:
            raise ValueError("Record the source of the explicit next-service instruction")
        return self


class ServiceEvent(ServiceInput):
    vehicle_key: str = Field(pattern=r"^[a-f0-9]{64}$")


def add_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def roadmap(rows, vehicle, diagnostic, today=None):
    today = today or local_date()
    events, unclassified = [], []
    for row in rows:
        if row.get("kind") != "maintenance" or row.get("confidence") == "invalid":
            continue
        if not row.get("service_event"):
            unclassified.append({"record_id": row["id"], "date": row["date"], "title": row["title"], "mileage": row.get("mileage"),
                "confidence": row.get("confidence", "unverified"), "notes": row.get("notes", "")[:1000],
                "date_role": "Unclassified ledger date; not a verified service-completion date",
                "vehicle_binding": "not recorded", "used_as_service_anchor": False})
            continue
        try:
            event = ServiceEvent.model_validate(row["service_event"])
        except ValueError:
            continue
        if event.vehicle_key == vehicle["vehicle_key"]:
            events.append({"record_id": row["id"], "record_confidence": row.get("confidence"), **event.model_dump(mode="json")})
    current = vehicle.get("current_mileage")
    baseline = vehicle.get("goal_start_mileage")
    target = None if baseline is None else baseline + vehicle["additional_miles_goal"]
    items, milestones = [], []
    for ident, spec in (SERVICES.items() if vehicle["catalog_supported"] else []):
        matching = [e for e in events if e["item"] == ident or (ident == "dpf_check" and e["item"] == "dpf_replacement")]
        documented = [e for e in matching if e["evidence_quality"] == "documented" and e["record_confidence"] == "confirmed"]
        latest = max(documented, key=lambda e: (e["completed_on"], e["record_id"])) if documented else None
        reported = max(matching, key=lambda e: (e["completed_on"], e["record_id"])) if matching else None
        due_mileage = due_date = None
        interval = spec["miles"]
        status, basis = "history needed", "No documented service anchor"
        if latest:
            completed = date.fromisoformat(latest["completed_on"])
            due_mileage, due_date = latest["next_due_mileage"], latest["next_due_date"]
            basis = "recorded next-service instruction" if due_mileage is not None or due_date else "factory interval planning projection"
            if ident == "dpf_check" and latest["item"] == "dpf_replacement":
                interval = 120000
            if due_mileage is None and latest["mileage"] is not None and interval:
                due_mileage = latest["mileage"] + interval
            if due_date is None and spec["months"]:
                due_date = add_months(completed, spec["months"]).isoformat()
            if current is not None and latest["mileage"] is not None and latest["mileage"] > current:
                status = "mileage conflict"
            elif due_mileage is None and due_date is None:
                status = "confirm interval" if ident == "timing_belt" else "service mileage needed"
            else:
                miles_left = None if current is None or due_mileage is None else due_mileage - current
                days_left = None if due_date is None else (date.fromisoformat(due_date) - today).days
                if (miles_left is not None and miles_left <= 0) or (days_left is not None and days_left <= 0):
                    status = "due for review"
                elif (miles_left is not None and miles_left <= 2000) or (days_left is not None and days_left <= 90):
                    status = "plan next"
                elif due_mileage is not None and current is None and due_date is None:
                    status = "current mileage needed"
                else:
                    status = "monitor"
        item = {"id": ident, "label": spec["label"], "status": status, "basis": basis,
                "last_documented": latest, "latest_reported": reported,
                "due_mileage": due_mileage, "due_date": due_date,
                "miles_remaining": due_mileage - current if due_mileage is not None and current is not None and status != "mileage conflict" else None,
                "factory_interval_miles": spec["miles"], "factory_interval_months": spec["months"],
                "source": SOURCE + "#page=" + str(spec["page"])}
        if ident == "timing_belt":
            item["note"] = "The factory card lists the first replacement at 130,000 mi. Record replacement history and a documented next interval; no repeat belt interval is assumed."
        elif ident == "dpf_check":
            item["note"] = "First check at 120,000 mi or 120,000 mi after replacement; subsequent checks every 20,000 mi when replacement is not indicated. This is an inspection, not an automatic replacement."
        elif ident == "brake_fluid":
            item["note"] = "The factory first change is at three years, followed by two-year intervals. A documented change date anchors this plan."
        else:
            item["note"] = "A reported service stays visible but does not establish a documented due date."
        items.append(item)
        if target is not None and current is not None and due_mileage is not None and status not in ("mileage conflict", "history needed"):
            # Explicit next-mileage instructions create one milestone only; their
            # future repetition is not invented. DPF replacement resumes 20k checks.
            step = 20000 if ident == "dpf_check" else spec["miles"]
            if latest and latest["next_due_mileage"] is not None:
                step = None
            planned = due_mileage
            while planned <= target:
                if planned >= current:
                    milestones.append({"item": ident, "label": spec["label"], "mileage": planned,
                                       "basis": "planning projection" if step else "recorded next-service instruction"})
                if not step or len(milestones) >= 200:
                    break
                planned += step
    priorities = repair.plan(diagnostic)["tasks"]
    projection_note = "The factory card covers the USA 2013 Jetta TDI through 130,000 mi. Later cycles are planning projections; confirm the current VIN-specific schedule with the servicing shop. Missing history is not proof a service is overdue. This plan does not determine roadworthiness."
    if unclassified:
        # The existing JARVIS bridge already preserves this plan note. Keep
        # legacy statements visible without inventing completion dates or
        # promoting a recording date/mileage into an interval anchor.
        refs = [str(r["title"])[:160] + " (record " + str(r["record_id"]) + "; " + r["confidence"] + "): " + " ".join(r["notes"].split())[:200] for r in unclassified[:8]]
        projection_note += " There are " + str(len(unclassified)) + " legacy maintenance records: " + "; ".join(refs) + ". These are unclassified statements, not verified completion anchors. Their ledger dates/mileages and current-vehicle applicability need review. A zero structured-history count does not mean no past work was reported."
        if len(unclassified) > 8:
            projection_note += " Additional legacy entries are available in MECHANIC."
    return {"items": items, "service_types": [{"id": key, "label": value["label"]} for key, value in SERVICES.items()] + [{"id": "dpf_replacement", "label": "DPF replacement"}],
            "diagnostic_priorities": priorities, "history": sorted(events, key=lambda e: (e["completed_on"], e["record_id"]), reverse=True),
            "unclassified_history": unclassified, "history_summary": {"structured_entry_count": len(events), "unclassified_entry_count": len(unclassified),
                "documented_anchor_count": sum(e["evidence_quality"] == "documented" and e["record_confidence"] == "confirmed" for e in events)},
            "current_mileage": current, "baseline_mileage": baseline,
            "target_mileage": target, "additional_miles_goal": vehicle["additional_miles_goal"],
            "milestones": sorted(milestones, key=lambda m: (m["mileage"], m["label"])),
            "source": SOURCE, "supported": vehicle["catalog_supported"],
            "projection_note": projection_note}

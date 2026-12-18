"""Private, evidence-attributed landed and installed quotes. Unknown is never zero."""
from datetime import date
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from mechanic.vehicle import fitment_confirmed
from mechanic.clock import local_date

Money = Annotated[int, Field(strict=True, ge=0, le=100000000)]
FIELDS = {
    "shipping_cents": "Shipping", "tax_cents": "Tax", "fees_cents": "Other fees",
    "core_deposit_cents": "Core deposit", "hardware_cents": "Required hardware",
    "consumables_cents": "Required fluids and consumables", "labor_cents": "Labor",
}
DELIVERED = ("shipping_cents", "tax_cents", "fees_cents", "core_deposit_cents")
INSTALLED = (*DELIVERED, "hardware_cents", "consumables_cents", "labor_cents")


class CostQuoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_id: str = Field(min_length=1, max_length=60)
    scope: Literal["delivered part", "installed repair"] = "delivered part"
    quantity: int = Field(default=1, strict=True, ge=1, le=99)
    destination_zip: str = Field(pattern=r"^[0-9]{5}$")
    observed_on: date
    valid_until: date | None = None
    basis: Literal["checkout observation", "written supplier quote", "shop quote"] = "checkout observation"
    reference: str = Field(min_length=5, max_length=500)
    shop: str = Field(default="", max_length=100)
    unit_price_cents: Money | None = None
    shipping_cents: Money | None = None
    tax_cents: Money | None = None
    fees_cents: Money | None = None
    core_deposit_cents: Money | None = None
    hardware_cents: Money | None = None
    consumables_cents: Money | None = None
    labor_cents: Money | None = None
    potential_core_refund_cents: Money | None = None
    zero_costs_confirmed: bool = False
    parts_warranty: str = Field(default="", max_length=500)
    labor_warranty: str = Field(default="", max_length=500)
    availability: Literal["unknown", "in stock", "backorder", "out of stock"] = "unknown"
    diagnosis_reference: str = Field(default="", max_length=500)
    notes: str = Field(default="", max_length=1000)

    @model_validator(mode="after")
    def check_quote(self):
        if self.observed_on > local_date():
            raise ValueError("Quote observation date cannot be in the future")
        if self.valid_until is not None and self.valid_until < self.observed_on:
            raise ValueError("Quote validity cannot end before its observation date")
        if self.unit_price_cents == 0:
            raise ValueError("Enter a positive item price or leave it unknown")
        required = INSTALLED if self.scope == "installed repair" else DELIVERED
        if any(getattr(self, k) == 0 for k in required) and not self.zero_costs_confirmed:
            raise ValueError("Confirm that entered zero amounts are explicitly included or free")
        if self.scope == "delivered part" and any(getattr(self, k) is not None for k in ("hardware_cents", "consumables_cents", "labor_cents")):
            raise ValueError("Hardware, consumables and labor belong to the installed-repair scope")
        if self.scope == "installed repair" and not self.shop:
            raise ValueError("Name the shop for an installed-repair quote")
        if self.potential_core_refund_cents is not None:
            if self.core_deposit_cents is None or self.potential_core_refund_cents > self.core_deposit_cents:
                raise ValueError("Core refund requires a known deposit and cannot exceed it")
        total = (self.unit_price_cents or 0) * self.quantity + sum(getattr(self, k) or 0 for k in required)
        if total > 100000000:
            raise ValueError("Quote exceeds the supported total")
        return self


class CostQuote(CostQuoteInput):
    family: str = Field(min_length=1, max_length=10)
    part_number: str = Field(min_length=1, max_length=100)
    brand: str = Field(min_length=1, max_length=100)
    condition: str = Field(min_length=1, max_length=40)
    supplier: str = Field(min_length=1, max_length=100)
    vehicle_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    price_origin: Literal["owner-entered quote", "catalog snapshot"] = "owner-entered quote"
    catalog_retrieved_at: str | None = None


def freeze(payload, offer, vehicle):
    values = payload.model_dump()
    origin, captured = "owner-entered quote", None
    # The form can visibly prefill a catalog price. Clearing that field means
    # unknown; never silently refill it while saving an owner observation.
    if (values["unit_price_cents"] is not None and offer.get("live")
            and values["unit_price_cents"] == offer.get("item_price_cents")
            and payload.observed_on == local_date()):
        captured = offer["retrieved_at"]
    return CostQuote(**values, family=offer["family"], part_number=offer["part_number"], brand=offer["brand"],
                     condition=offer["condition"], supplier=offer["supplier"], vehicle_key=vehicle["vehicle_key"],
                     price_origin=origin, catalog_retrieved_at=captured)


def totals(quote):
    required = INSTALLED if quote.scope == "installed repair" else DELIVERED
    parts = None if quote.unit_price_cents is None else quote.unit_price_cents * quote.quantity
    missing = (["Item price"] if parts is None else []) + [FIELDS[k] for k in required if getattr(quote, k) is None]
    known = (parts or 0) + sum(getattr(quote, k) or 0 for k in required)
    cash = None if missing else known
    net = None
    if cash is not None:
        if quote.core_deposit_cents == 0:
            net = cash
        elif quote.potential_core_refund_cents is not None:
            net = cash - quote.potential_core_refund_cents
    return {"parts_subtotal_cents": parts, "known_subtotal_cents": known, "cash_due_cents": cash,
            "known_component_count": int(parts is not None) + sum(getattr(quote, k) is not None for k in required),
            "conditional_net_cents": net, "missing_components": missing,
            "delivered_total_cents": cash if quote.scope == "delivered part" else None,
            "installed_total_cents": cash if quote.scope == "installed repair" else None,
            "complete": not missing}


def compare(rows, vehicle, family, today=None):
    today = today or local_date()
    found = []
    for row in rows:
        if row.get("kind") != "costquote" or row.get("confidence") == "invalid" or not row.get("cost_quote"):
            continue
        try:
            q = CostQuote.model_validate(row["cost_quote"])
        except ValueError:
            continue
        if q.family != family:
            continue
        evidence = fitment_confirmed(rows, vehicle, q.source_id, q.part_number)
        current_vehicle = q.vehicle_key == vehicle["vehicle_key"]
        current_destination = not vehicle.get("pricing_zip") or q.destination_zip == vehicle["pricing_zip"]
        expiry = q.valid_until if q.valid_until and q.basis != "checkout observation" else q.observed_on
        current = q.observed_on <= today <= expiry
        data = {"record_id": row["id"], **q.model_dump(mode="json"), **totals(q),
                "current_vehicle": current_vehicle, "current_destination": current_destination,
                "current": current, "comparison_until": expiry.isoformat(),
                "validity_basis": "recorded quote expiry" if q.valid_until and q.basis != "checkout observation" else "same-day observation only",
                "fitment_recorded": bool(evidence) and current_vehicle, "superseded": False}
        gates = []
        if not data["complete"]: gates.append("Complete the missing costs")
        if not current_vehicle: gates.append("Vehicle identity changed")
        if not current_destination: gates.append("Delivery ZIP differs")
        if not current: gates.append("Quote needs a current check")
        if not data["fitment_recorded"]: gates.append("Record supplier VIN confirmation")
        elif not evidence.get("oe_reference"): gates.append("Record the confirmed OE/supersession reference")
        if len(q.parts_warranty) < 5: gates.append("Confirm parts warranty terms")
        if q.availability != "in stock": gates.append("Confirm stock")
        if q.scope == "installed repair":
            if len(q.labor_warranty) < 5: gates.append("Confirm labor warranty terms")
            if len(q.diagnosis_reference) < 5: gates.append("Record the shop's repair findings")
        data["review_gates"] = gates
        data["ready_for_review"] = not gates
        found.append(data)
    # Keep quote history, but only the latest observation for a particular
    # seller/shop, scope, quantity, destination and vehicle can compete.
    newest = {}
    for q in found:
        key = (q["source_id"], q["shop"].casefold(), q["scope"], q["quantity"], q["destination_zip"], q["vehicle_key"], q["condition"])
        if key not in newest or (q["observed_on"], q["record_id"]) > (newest[key]["observed_on"], newest[key]["record_id"]):
            newest[key] = q
    active_ids = {q["record_id"] for q in newest.values()}
    groups = {}
    for q in found:
        q["superseded"] = q["record_id"] not in active_ids
        if q["superseded"]:
            q["review_gates"].append("Superseded by a newer observation")
            q["ready_for_review"] = False
        if q["superseded"] or not q["current_vehicle"]:
            continue
        key = (q["scope"], q["quantity"], q["destination_zip"], q["condition"])
        groups.setdefault(key, []).append(q)
    comparisons = []
    for (scope, quantity, destination, condition), quotes in groups.items():
        complete = [q for q in quotes if q["complete"] and q["current"] and q["current_destination"]]
        best = min(complete, key=lambda q: q["cash_due_cents"]) if complete else None
        ready = [q for q in complete if q["ready_for_review"]]
        recommended = min(ready, key=lambda q: q["cash_due_cents"]) if ready else None
        comparisons.append({"scope": scope, "quantity": quantity, "destination_zip": destination, "condition": condition,
                            "quote_ids": [q["record_id"] for q in quotes],
                            "lowest_complete_quote_id": best["record_id"] if best else None,
                            "ready_quote_id": recommended["record_id"] if recommended else None,
                            "complete_quote_count": len(complete),
                            "cash_spread_cents": max(q["cash_due_cents"] for q in complete) - best["cash_due_cents"] if len(complete) > 1 else None})
    return {"quotes": sorted(found, key=lambda q: (q["observed_on"], q["record_id"]), reverse=True),
            "comparisons": comparisons, "destination_zip": vehicle.get("pricing_zip", ""),
            "money_fields": FIELDS, "currency": "USD",
            "policy": "Compare the same scope, quantity, condition and delivery ZIP. Rank current complete quotes by cash due; possible core refunds remain conditional. Ready for review never authorizes a purchase or repair."}

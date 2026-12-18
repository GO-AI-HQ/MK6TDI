"""Private identity; only the official NHTSA decoder receives a VIN, never price sources."""
import hashlib
import json
import re
from datetime import datetime, timezone
import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator


class VehicleProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: int = Field(default=2013, ge=1980, le=2100)
    make: str = Field(default="Volkswagen", min_length=1, max_length=60)
    model: str = Field(default="Jetta", min_length=1, max_length=60)
    engine_code: str = Field(default="", max_length=20)
    transmission: str = Field(default="", max_length=30)
    vin: str = Field(default="", max_length=17)
    build_date: str = Field(default="", max_length=30)
    emissions: str = Field(default="", max_length=100)
    additional_miles_goal: int = Field(default=250000, ge=1000, le=1000000)
    pricing_zip: str = Field(default="", pattern=r"^(?:[0-9]{5})?$")
    goal_start_mileage: int | None = Field(default=None, ge=0, le=2000000)

    @field_validator("vin")
    @classmethod
    def validate_vin(cls, value):
        value = value.strip().upper()
        if value and not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", value):
            raise ValueError("VIN must contain 17 letters/digits without I, O or Q")
        return value

    @field_validator("engine_code", "transmission")
    @classmethod
    def normalize(cls, value):
        return value.strip().upper()

    @field_validator("make", "model")
    @classmethod
    def strip_name(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Vehicle name cannot be blank")
        return value


async def decode_identity(profile):
    if not profile.vin:
        return {"status": "VIN needed"}
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False) as client:
            response = await client.get("https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValuesExtended/" + profile.vin,
                                        params={"format": "json", "modelyear": str(profile.year)})
            response.raise_for_status()
            data = response.json()["Results"][0]
        fields = {k: str(data.get(k) or "")[:100] for k in ("ModelYear", "Make", "Model", "FuelTypePrimary", "TransmissionStyle", "BodyClass", "Trim")}
        matched = (data.get("ErrorCode") == "0" and fields["ModelYear"] == str(profile.year)
                   and fields["Make"].casefold() == profile.make.casefold()
                   and fields["Model"].casefold() == profile.model.casefold()
                   and fields["FuelTypePrimary"].casefold() == "diesel")
        return {"status": "basic identity matched" if matched else "identity conflict; review needed",
                "fields": fields, "source": "https://vpic.nhtsa.dot.gov/", "checked_at": datetime.now(timezone.utc).isoformat(),
                "limit": "VIN decoding confirms basic vehicle identity, not engine code, gearbox build, emissions approval or part fitment."}
    except Exception:
        return {"status": "decoder unavailable", "source": "https://vpic.nhtsa.dot.gov/"}


def identity(rows, diagnostic):
    valid = [r for r in rows if r.get("confidence") != "invalid"]
    saved = [r for r in valid if r.get("kind") == "vehicle" and r.get("vehicle_profile")]
    latest = max(saved, key=lambda r: (r["date"], r["id"])) if saved else None
    profile = VehicleProfile.model_validate(latest["vehicle_profile"]) if latest else VehicleProfile()
    controllers = diagnostic.get("controller_identities", {})
    engine, gearbox = controllers.get("01", {}), controllers.get("02", {})
    engine_supported = engine.get("confidence") == "confirmed" and engine.get("software_number", "").upper().startswith("03L997030")
    gearbox_supported = gearbox.get("confidence") == "confirmed" and gearbox.get("hardware_number", "").upper().startswith("02E")
    if not latest:
        # These remain controller-supported candidates, not decoded build data.
        if engine_supported:
            profile.engine_code = "CJAA"
        if gearbox_supported:
            profile.transmission = "DQ250"
        vins = set()
        for row in valid:
            if row.get("kind") == "scan":
                vins.update(re.findall(r"\bVIN\s*[:=]\s*([A-HJ-NPR-Z0-9]{17})\b", row.get("notes", "").upper()))
        if len(vins) == 1:
            profile.vin = vins.pop()
    data = profile.model_dump()
    conflicts = []
    scan_vins = {vin for row in valid if row.get("kind") == "scan"
                 for vin in re.findall(r"\bVIN\s*[:=]\s*([A-HJ-NPR-Z0-9]{17})\b", row.get("notes", "").upper())}
    if latest and profile.vin and any(vin != profile.vin for vin in scan_vins):
        conflicts.append("Saved VIN differs from a stored scan; separate vehicle records before comparing parts")
    if latest and engine_supported and profile.engine_code != "CJAA":
        conflicts.append("Saved engine differs from the recorded controller family")
    if latest and gearbox_supported and profile.transmission != "DQ250":
        conflicts.append("Saved transmission differs from the recorded DSG controller")
    supported = (profile.year == 2013 and profile.make.casefold() == "volkswagen"
                 and profile.model.casefold() == "jetta" and profile.engine_code == "CJAA"
                 and profile.transmission == "DQ250" and not conflicts)
    fingerprint = {k: v for k, v in data.items() if k not in ("additional_miles_goal", "pricing_zip", "goal_start_mileage")}
    fingerprint["controllers"] = {module: {k: c.get(k) for k in ("software_number", "software_version", "hardware_number", "hardware_version")}
                                  for module, c in controllers.items() if module in ("01", "02")}
    key = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()
    miles = [r for r in valid if r.get("mileage") is not None and r.get("kind") not in ("catalog", "vehicle", "fitment")]
    mileage_row = max(miles, key=lambda r: (r["date"], not bool(r.get("service_event")), r["id"])) if miles else None
    try:
        decode = json.loads(latest.get("notes", "{}")) if latest else {"status": "not checked"}
    except (ValueError, TypeError):
        decode = {"status": "not checked"}
    return {**data, "vehicle_key": key, "profile_saved": latest is not None, "vin_decode": decode,
            "profile_basis": "owner-saved vehicle" if latest else "model profile and recorded controllers",
            "catalog_supported": supported, "conflicts": conflicts,
            "vin_status": "recorded; supplier confirmation still required" if profile.vin else "VIN needed",
            "current_mileage": mileage_row["mileage"] if mileage_row else None,
            "mileage_date": mileage_row["date"] if mileage_row else None,
            "controller_evidence": [{"module": c["module"], "software_number": c["software_number"],
                                      "hardware_number": c["hardware_number"], "confidence": c["confidence"]}
                                     for c in controllers.values()],
            "fitment_note": "Filtered for the recorded application. VIN presence alone never confirms a part; suffix, build and emissions exceptions still require supplier confirmation."}


def fitment_confirmed(rows, vehicle, source_id, part_number):
    if not vehicle.get("vin"):
        return None
    matching = []
    for row in rows:
        if row.get("kind") != "fitment" or row.get("confidence") != "confirmed":
            continue
        try:
            evidence = json.loads(row.get("notes", ""))
        except (ValueError, TypeError):
            continue
        if (evidence.get("vehicle_key") == vehicle["vehicle_key"]
                and evidence.get("source_id") == source_id
                and evidence.get("part_number") == part_number):
            matching.append({"date": row["date"], "id": row["id"], **evidence})
    return max(matching, key=lambda e: (e["date"], e["id"])) if matching else None

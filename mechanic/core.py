import re
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    kind: Literal["scan", "telemetry", "maintenance", "quote", "fault", "chart"]
    date: date
    mileage: int | None = Field(default=None, ge=0, le=2000000)
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(default="", max_length=50000)
    code: str | None = Field(default=None, max_length=16)
    value: float | None = None
    unit: str | None = Field(default=None, max_length=32)
    condition: str = Field(default="", max_length=300)
    confidence: Literal["confirmed", "provisional", "unverified", "invalid"] = "unverified"
    cost: float | None = Field(default=None, ge=0, le=1000000)

CODE = re.compile(r"^(?:[PBCU][0-9A-F]{4}|[0-9]{5})$")
# Original summaries, not copied manufacturer tables.
FAULTS = {
 "P2002": {"title":"Particulate filter efficiency below threshold", "checks":["Confirm exact DTC and status","Inspect pressure sensor and hoses","Assess filter integrity and soot downstream; cleaning will not repair substrate damage"], "source":"https://wiki.ross-tech.com/wiki/index.php/18434/P2002/008194"},
 "P0401": {"title":"EGR insufficient flow", "checks":["Compare specified and actual airflow","Inspect EGR passage/filter and intake leaks","Check for related DPF efficiency fault"], "source":"https://wiki.ross-tech.com/wiki/index.php/16785/P0401/001025"},
 "P068A": {"title":"ECM power relay de-energized too early", "checks":["Preserve freeze frame and occurrence data","Check battery, grounds, relay and power supply"], "source":"https://wiki.ross-tech.com/wiki/index.php/P068A/001674"},
 "01314": {"title":"Engine control module communication fault", "checks":["Determine static versus intermittent status","Check power supply and communication wiring","Inspect ABS/ESC warning status before driving"], "source":"https://wiki.ross-tech.com/wiki/index.php/01314"},
}

def normalize_code(code: str) -> str:
    code = code.strip().upper()
    if not CODE.fullmatch(code):
        raise ValueError("Enter a five-character SAE or VAG diagnostic code")
    return code

def extract_codes(raw: str) -> list[str]:
    # SAE codes only: five-digit numbers in scan text may be mileage or other values.
    return sorted(set(re.findall(r"(?<![A-Z0-9])[PBCU][0-9A-F]{4}(?![A-Z0-9])", raw.upper())))

def assess(records: list[dict]) -> list[dict]:
    codes = set()
    for r in records:
        if r["kind"] == "fault" and r.get("code"):
            codes.add(r["code"].upper())
        if r["kind"] == "scan":
            codes.update(extract_codes(r["notes"]))
    findings = []
    if "P2002" in codes and "P0401" in codes:
        findings.append({"priority":"investigate","text":"Combined DPF efficiency and EGR flow codes: check the applicable VW bulletin and filter integrity before authorizing cleaning. Historical codes are not proof of an active fault."})
    if "P068A" in codes or "01314" in codes:
        findings.append({"priority":"safety","text":"Review power supply and communication faults, including ABS/ESC status. An active braking warning or abnormal braking requires professional assessment before driving."})
    if any(r["kind"] == "telemetry" and r["confidence"] != "confirmed" for r in records):
        findings.append({"priority":"data quality","text":"Unconfirmed readings exist. Do not use them to decide filter replacement, regeneration or safe driving."})
    return findings

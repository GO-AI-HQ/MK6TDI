"""Import owner-supplied reports without implying a live connection or fault status."""
from datetime import date
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from mechanic.clock import local_date


class ScanCapture(BaseModel):
    model_config=ConfigDict(extra="forbid")
    source: Literal["OBDeleven","Other OBD app"]
    captured_on: date
    vehicle_key: str=Field(pattern=r"^[0-9a-f]{64}$")


class ScanInput(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    source: Literal["OBDeleven","Other OBD app"]="OBDeleven"
    captured_on: date
    mileage: int | None=Field(default=None,strict=True,ge=0,le=2000000)
    text: str=Field(min_length=10,max_length=50000)

    @model_validator(mode="after")
    def check(self):
        if self.captured_on>local_date():raise ValueError("Scan date cannot be in the future")
        if any(ord(c)<32 and c not in "\r\n\t" for c in self.text):raise ValueError("Paste a plaintext scan report")
        return self


def decode_codes(raw):
    # Preserve an optional VAG two-digit subtype, but never treat numeric
    # odometer values or controller part numbers as fault codes.
    found={}
    for match in re.finditer(r"(?<![A-Z0-9])([PBCU][0-9A-F]{4})([0-9A-F]{2})?(?![A-Z0-9])",raw.upper()):
        code,subtype=match.groups()
        found.setdefault(code,set()).add(code+(subtype or ""))
    for match in re.finditer(r"(?im)^\s*(?:DTC|FAULT CODE|TROUBLE CODE)\s*[:=]\s*([0-9]{5})\b",raw):
        found.setdefault(match[1],set()).add(match[1])
    return [{"code":code,"reported_forms":sorted(forms),"status":"not verified"} for code,forms in sorted(found.items())]


def summary(rows,profile):
    candidates=[r for r in rows if r.get("kind")=="scan" and r.get("confidence")!="invalid"
                and (r.get("scan_capture") or {}).get("vehicle_key")==profile["vehicle_key"]]
    latest=max(candidates,key=lambda r:(r["date"],r["id"])) if candidates else None
    if latest is None:
        return {"status":"Fresh scan report needed","record_id":None,"captured_on":None,"source":None,"codes":[],
                "note":"Existing historical records remain visible. Import a complete report to review the latest reported codes."}
    codes=decode_codes(latest["notes"])
    return {"status":"Imported report; fault status unverified","record_id":str(latest["id"]),"captured_on":latest["date"],
            "source":latest["scan_capture"]["source"],"codes":codes,
            "note":"Codes were extracted from supplied text; no code proves a failed part. Missing codes do not prove they cleared or that every module was scanned."}

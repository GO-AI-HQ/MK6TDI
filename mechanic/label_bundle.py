"""Bundled original export-label descriptions, with explicit mapping limits."""
import copy
import hashlib
import json
import re
from mechanic.profiles import PROFILES

VERSION = "1.0.0"
TARGETS = {
    "cjaa": {"module": "01", "software_number": "03L997030M", "software_version": "9983", "hardware_number": "03L907309AA", "hardware_version": "78"},
    "dq250": {"module": "02", "software_number": "02E300062B", "software_version": "9430", "hardware_number": "02E927770AL", "hardware_version": "F10"},
}


def definitions():
    packs = []
    for key, profile in PROFILES.items():
        fields = []
        for channel in profile["channels"]:
            aliases = channel["aliases"]
            numbered = [a for a in aliases if re.match(r"^Channel\s+[0-9]+:", a, re.I)]
            named = [a for a in aliases if a not in numbered]
            fields.append({"id": channel["id"], "system": channel["system"], "kind": channel["kind"],
                "description": named[0].rsplit(":", 1)[-1].strip() if named else channel["id"].replace("_", " "),
                "export_header_aliases": named, "unverified_numbered_aliases": numbered,
                "expected_unit": channel["expected_unit"], "unit_evidence": channel["unit_status"],
                "candidate_block": channel["candidate_block"], "reference": channel["reference"],
                "source_basis": "Observed export-header names and original MECHANIC profile descriptions",
                "numbered_channel_mapping_verified": False,
                "raw_decoder": None})
        packs.append({"id": key, "name": profile["name"], "target_identity": TARGETS[key], "descriptions": fields,
            "description_count": len(fields), "verified_numbered_mapping_count": 0})
    return packs


def bundle(controllers=None):
    definitions_data = definitions()
    digest = hashlib.sha256(json.dumps(definitions_data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    packs = copy.deepcopy(definitions_data)
    for pack in packs:
        target = pack["target_identity"]
        recorded = (controllers or {}).get(target["module"], {})
        identity = {key: recorded.get(key) for key in ("module", "software_number", "software_version", "hardware_number", "hardware_version", "confidence")}
        matched = recorded.get("confidence") == "confirmed" and all(recorded.get(k) == v for k, v in target.items())
        pack.update(recorded_controller=identity, controller_identity_matches=matched,
                    applicability="Recorded controller identity matches; numbered channel meanings still require validation" if matched else "Reference descriptions only; recorded controller identity is missing or differs")
    return {"schema_version": 1, "version": VERSION, "revision": digest, "name": "MECHANIC CJAA / DQ250 export-label bundle",
        "description_count": sum(p["description_count"] for p in packs), "packs": packs,
        "distribution": "Original MECHANIC descriptions and observed header names; no proprietary controller-label corpus is included",
        "limits": ["This bundle is for MECHANIC; it is not an OBDeleven bulk-label import file.",
            "A controller identity match does not verify a numeric channel's meaning, scaling or unit.",
            "Candidate block references and numbered aliases are reference hints, never an active raw decoder.",
            "Unknown numbered channels and units remain unknown. No values are rescaled or replaced.",
            "This describes exported observations; it does not establish a live scanner connection."]}


def summary(controllers=None):
    data = bundle(controllers)
    return {key: data[key] for key in ("version", "revision", "description_count", "limits")} | {
        "download_path": "/api/labels/bundle",
        "packs": [{k: pack[k] for k in ("id", "name", "description_count", "controller_identity_matches", "applicability", "verified_numbered_mapping_count")} for pack in data["packs"]]}

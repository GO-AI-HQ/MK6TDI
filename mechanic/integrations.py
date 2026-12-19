"""Pinned upstream capability registry. No automatic installation or vehicle access."""
from mechanic import openvag, upstreams, offline

# Revisions reviewed 2026-12-17. References are not installed dependencies.
SOURCES = [
 ("OpenVAG","407d5e042cf46d55087ed4ae4e056605f2b04f08","Fault/component reference","adapter","Authorized SQLite data or trusted API"),
 ("vag-blocks","dd08cd0701b2b9319b40fb3c5005549bc392eda2","Plaintext measuring-block labels; CSV workflow","format-compatible preview","Authorized controller-specific plaintext labels; no upstream GPL code bundled"),
 ("PyVCDS","45c95dc700a4aa2d46aefb6faf0a09bdb42d4a09","Plaintext label interpretation; TP2.0/KWP2000 reference","format-compatible preview","Authorized labels; no CLB decryption or direct vehicle access"),
 ("vag-tool","17a54b1ec729c098b0a2dc8ff7a958cb7381d058","TP2.0/KWP2000 and freeze-frame reference","reference only","Different engine target (BMN); compatible local CAN hardware and safety review"),
 ("mcd-diag-rs","3c4306121611e7baa78caecf4b89dd273719114b","ASAM-MCD conversion reference","blocked","Authorized database; applicability to KWP2000 must be established"),
 ("obd-mcp-server","d317182138804af555214321bb57e9ec7139abfc","Read-only diagnostic policy and simulator","reference only","Separate MCP dependency environment; simulator passed in isolated CI; runtime adapter pending"),
 ("obd2-mcp","fa378ac836adef077ff0b0cef63bb6f38d06168a","Standard OBD-II reports and mock vehicle","reference only","Node runtime; mock and MCP acceptance passed in isolated CI; runtime adapter pending"),
 ("OBD2-mcp2","32a707b4fa3e6df75145da28a5b4933c8789af0d","Bluetooth serial OBD-II readout","blocked","Compatible ELM327 SPP hardware; OBDeleven compatibility not established"),
 ("obdium","d27529b1f35131c45f3955b92af00f69c82724b5","Desktop graphs, fault and readiness workflows","reference only","Separate desktop runtime; GPL obligations if code reused"),
 ("vagcan","81893f6c3d492ff670f7d0c9c7418cb46dfb4455","CAN diagnostic and virtual-car tooling","blocked","Compatible hardware, authorized database and simulator validation"),
]

# Evidence is tied to the pinned revisions above; it does not imply an installed runtime.
SIMULATOR_ACCEPTANCE = {
    "obd-mcp-server": {
        "revision": "d317182138804af555214321bb57e9ec7139abfc",
        "checks": ["synthetic stdio acceptance"],
    },
    "obd2-mcp": {
        "revision": "fa378ac836adef077ff0b0cef63bb6f38d06168a",
        "checks": ["mock vehicle demo", "MCP stdio tool acceptance"],
    },
}
ACCEPTANCE_RUN = "https://github.com/GO-AI-HQ/MK6TDI/actions/runs/50321656231"

def registry():
    provider=openvag.status()
    entries=[]
    for name,revision,capability,stage,dependency in SOURCES:
        receipt = upstreams.status(name) if name in upstreams.REVISIONS and upstreams.REVISIONS[name] == revision else (offline.status(name) if name in offline.REVISIONS and offline.REVISIONS[name] == revision else None)
        executed = bool(receipt and (receipt["status"] == "operational — simulator verified" or receipt.get("passed") is True))
        runtime=receipt["status"] if receipt else (provider["status"] if name=="OpenVAG" else ("preview available" if stage=="format-compatible preview" else "not connected"))
        if receipt and receipt["status"] != "not installed":
            stage = "installed simulator adapter" if name in upstreams.REVISIONS else "installed offline subset"
            dependency = offline.SCOPES[name] if name in offline.SCOPES else "No vehicle transport connected; synthetic acceptance reads only"
        validation=SIMULATOR_ACCEPTANCE.get(name)
        tested=validation is not None and validation["revision"]==revision
        entries.append({"name":name,"revision":revision,"source":"https://github.com/GO-AI-HQ/"+name+"/tree/"+revision,
                        "capability":capability,"integration":stage,"runtime":runtime,
                        "dependency":dependency,"upstream_code_executed":executed,"runtime_validation":receipt,
                        "offline_example":offline.EXAMPLES.get(name) if name != "OpenVAG" else None,
                        "full_application_active":False if name in offline.REVISIONS else None,
                        "simulator_validation":({"status":"passed in current runtime","revision":revision,"checks":receipt["verified_reads"],"checked_at":receipt["checked_at"],"vehicle_access":False,"private_records_used":False} if receipt and receipt["status"] == "operational — simulator verified" else {"status":"passed in isolated CI","revision":revision,
                            "checks":validation["checks"],"evidence_url":ACCEPTANCE_RUN,
                            "vehicle_access":False,"private_records_used":False} if tested else {"status":"not validated"})})
    return {"repositories":entries,"openvag":provider,
            "scope":"This build supports three explicit MCP simulators and six offline workers. Actual installation and checks are shown below. Offline subsets do not activate complete desktop or hardware applications. OpenVAG code readiness is separate from reference corpus availability. Previews never enter vehicle evidence. Live scanner access is parked."}

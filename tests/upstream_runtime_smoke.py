"""Check the built container, not a substitute implementation of the servers."""
import json
import urllib.request
import base64
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mechanic.offline import EXAMPLES, BINARIES

BASE = "http://127.0.0.1:18080"
AUTH = "Basic " + base64.b64encode(b"mechanic:synthetic-test-password").decode()

def get(path):
    req = urllib.request.Request(BASE + path, headers={"Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)

registry = get("/api/integrations")
rows = {r["name"]: r for r in registry["repositories"]}
for name, count in (("obd-mcp-server", 7), ("obd2-mcp", 20), ("OBD2-mcp2",6)):
    receipt = rows[name]["runtime_validation"]
    assert rows[name]["upstream_code_executed"], (name, receipt)
    assert receipt["status"] == "operational — simulator verified", (name, receipt)
    assert receipt["advertised_tool_count"] == count
    assert len(receipt["verified_reads"]) == (5 if name=="OBD2-mcp2" else 4)
    assert not receipt["vehicle_access"] and not receipt["private_records_used"]
for name in ["OpenVAG","PyVCDS",*BINARIES]:
    row=rows[name]
    receipt=row["runtime_validation"]
    assert row["upstream_code_executed"] and receipt["passed"],(name,receipt)
    assert not row["full_application_active"]
    assert not receipt["vehicle_access"] and not receipt["private_records_used"]
    assert receipt["status"]==("code ready — corpus missing" if name=="OpenVAG" else "operational — offline subset verified")

def post(name,data):
    request=urllib.request.Request(BASE+"/api/integrations/offline/"+name,data=json.dumps(data).encode(),headers={"Authorization":AUTH,"Content-Type":"application/json"})
    with urllib.request.urlopen(request,timeout=20) as response:return json.load(response)

for name,example in EXAMPLES.items():
    if name=="OpenVAG":continue
    result=post(name,example)
    assert result["saved_to_vehicle"] is False and result["vehicle_applicability_verified"] is False
assert post("PyVCDS",EXAMPLES["PyVCDS"])["result"]["fields"][0]["group"]==10
assert post("vag-tool",{"operation":"group","bytes":[171,18,52]})["result"]["cells"]==[{"value":4660.0,"unit":"raw","known":False,"formula":171}]
short=post("mcd-diag-rs",{**EXAMPLES["mcd-diag-rs"],"bytes":[]})
assert short["result"]["rows"][0]["decode_error"]
assert get("/api/records") == [], "Simulator output entered vehicle records"
brief = get("/api/diagnostics")["decision_brief"]
assert not brief["maintenance"]["history"]
assert all(not costs["quotes"] for costs in brief["complete_costs"].values())
print("Three MCP simulators and seven offline/API workers passed inside the built container; OpenVAG corpus remains absent and vehicle ledger stayed empty.")

"""Check the built container, not a substitute implementation of the servers."""
import json
import urllib.request
import base64

BASE = "http://127.0.0.1:18080"
AUTH = "Basic " + base64.b64encode(b"mechanic:synthetic-test-password").decode()

def get(path):
    req = urllib.request.Request(BASE + path, headers={"Authorization": AUTH})
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)

registry = get("/api/integrations")
rows = {r["name"]: r for r in registry["repositories"]}
for name, count in (("obd-mcp-server", 7), ("obd2-mcp", 20)):
    receipt = rows[name]["runtime_validation"]
    assert rows[name]["upstream_code_executed"], (name, receipt)
    assert receipt["status"] == "operational — simulator verified", (name, receipt)
    assert receipt["advertised_tool_count"] == count
    assert len(receipt["verified_reads"]) == 4
    assert not receipt["vehicle_access"] and not receipt["private_records_used"]
assert get("/api/records") == [], "Simulator output entered vehicle records"
brief = get("/api/diagnostics")["decision_brief"]
assert not brief["maintenance"]["history"]
assert all(not costs["quotes"] for costs in brief["complete_costs"].values())
print("Both pinned upstream MCP runtimes passed inside the built container; vehicle ledger stayed empty.")

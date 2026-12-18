import asyncio
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from mechanic.api import app
from mechanic import upstreams, integrations, rockauto


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD", "synthetic-test-password")
    monkeypatch.setenv("MECHANIC_DB", str(tmp_path / "records.sqlite"))
    monkeypatch.delenv("MECHANIC_BUCKET", raising=False)
    monkeypatch.setattr(upstreams, "ROOT", tmp_path / "not-installed")
    return TestClient(app)


AUTH = ("mechanic", "synthetic-test-password")


def test_runtime_owner_boundary_and_no_vehicle_ledger(client, monkeypatch):
    token = "synthetic-reader-token-" * 3
    monkeypatch.setenv("MECHANIC_READ_TOKEN", token)
    path = "/api/integrations/validate"
    assert client.post(path, json={}).status_code == 401
    assert client.post(path, json={}, headers={"X-Mechanic-Read-Token": token}).status_code == 401
    assert client.post(path, json={}, auth=AUTH, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.post(path, json={}, auth=AUTH).status_code == 200
    assert client.get("/api/records", auth=AUTH).json() == []


def test_additive_jarvis_brief_contains_costs_care_and_actual_dependencies(client):
    result = client.get("/api/diagnostics", auth=AUTH).json()
    assert result["chart_count"] == 0
    brief = result["decision_brief"]
    assert set(brief["complete_costs"]) == {"dmf", "dpf", "egr", "dsg"}
    assert brief["maintenance"]["history"] == []
    assert len(brief["integrations"]["repositories"]) == 10
    assert "vin" not in brief["vehicle"]
    assert not any(r["upstream_code_executed"] for r in brief["integrations"]["repositories"])


def test_wrong_manifest_does_not_inherit_runtime_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(upstreams, "ROOT", tmp_path)
    (tmp_path / "manifest.json").write_text(json.dumps({"obd-mcp-server": "0" * 40}))
    monkeypatch.setattr(upstreams, "_receipts", {"obd-mcp-server": {"status": "operational — simulator verified"}})
    assert upstreams.status("obd-mcp-server")["status"] == "not installed"
    assert not next(r for r in integrations.registry()["repositories"] if r["name"] == "obd-mcp-server")["upstream_code_executed"]


def test_rockauto_receipts_survive_reload_but_not_endpoint_change(client, monkeypatch):
    monkeypatch.setenv("ROCKAUTO_MCP_URL", "https://catalog.invalid/mcp")
    monkeypatch.setenv("ROCKAUTO_MCP_APPROVED", "yes")
    async def success(url, part):
        return [{"partNumber": part, "manufacturer": "Synthetic manufacturer"}]
    monkeypatch.setattr(rockauto, "_call", success)
    assert client.post("/api/repair/rockauto/lookup", auth=AUTH, json={"part_number": "DMF126"}).status_code == 200
    status = client.get("/api/repair", auth=AUTH).json()["rockauto"]
    assert status["status"] == "catalog connection verified by stored request"
    assert status["last_listing_count"] == 1 and status["automated_lookup_enabled"]
    first_success = status["last_success_at"]
    async def failure(*args): raise ValueError("Synthetic failure")
    monkeypatch.setattr(rockauto, "_call", failure)
    client.post("/api/repair/rockauto/lookup", auth=AUTH, json={"part_number": "DMF126"})
    status = client.get("/api/repair", auth=AUTH).json()["rockauto"]
    assert status["status"] == "latest catalog request unavailable"
    assert status["last_success_at"] == first_success
    monkeypatch.setenv("ROCKAUTO_MCP_URL", "https://different.invalid/mcp")
    assert client.get("/api/repair", auth=AUTH).json()["rockauto"]["last_success_at"] is None


def test_probe_has_fixed_mock_connection_and_filters_environment(monkeypatch, tmp_path):
    commands, calls = [], []
    class Process:
        returncode = None
        def terminate(self): self.returncode = 0
        async def wait(self): return self.returncode
    async def spawn(*args, **kwargs):
        commands.append((args, kwargs))
        return Process()
    class Rpc:
        def __init__(self, process): pass
        async def send(self, method, params, notification=False):
            if method == "tools/list":
                return {"tools": [{"name": n} for n in ["read_dtcs", "read_freeze_frame", "read_live_data", "read_readiness", *[f"extra_{i}" for i in range(16)]]]}
            return {}
        async def tool(self, name, args):
            calls.append(name)
            return {"simulated": True}
    monkeypatch.setenv("MECHANIC_PASSWORD", "must-never-reach-child")
    monkeypatch.setenv("OBD2MCP_CONNECTION", "tcp:should-never-connect")
    monkeypatch.setattr(upstreams.asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(upstreams, "Rpc", Rpc)
    receipt = asyncio.run(upstreams.probe("obd2-mcp"))
    args, options = commands[0]
    assert args[-2:] == ("--connection", "mock")
    assert "MECHANIC_PASSWORD" not in options["env"]
    assert options["env"]["OBD2MCP_CONNECTION"] == "mock"
    assert set(calls) == {"read_dtcs", "read_freeze_frame", "read_live_data", "read_readiness"}
    assert not receipt["vehicle_access"] and not receipt["private_records_used"]
    assert not Path(options["cwd"]).exists()
    async def real_data(self, name, args): return {"simulated": False}
    monkeypatch.setattr(Rpc, "tool", real_data)
    with pytest.raises(ValueError, match="Synthetic provenance"):
        asyncio.run(upstreams.probe("obd2-mcp"))

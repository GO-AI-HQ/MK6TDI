"""Bounded execution of pinned upstream MCP servers in hardware-free mode.

No caller-controlled command, tool, arguments, connection or vehicle data enters
these processes. Only execution receipts survive; synthetic readings are never
saved in the vehicle ledger or supplied to diagnostic correlation.
"""
import asyncio
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REVISIONS = {
    "obd-mcp-server": "d317182138804af555214321bb57e9ec7139abfc",
    "obd2-mcp": "fa378ac836adef077ff0b0cef63bb6f38d06168a",
    "OBD2-mcp2": "32a707b4fa3e6df75145da28a5b4933c8789af0d",
}
ROOT = Path("/opt/vehicle-upstreams")
NODE = Path("/usr/local/bin/node")
_receipts = {}
_lock = asyncio.Lock()


def installed(name):
    try:
        manifest = json.loads((ROOT / "manifest.json").read_text())
        entry = manifest[name]
        paths = ([ROOT / "python/.venv/bin/obd-mcp"] if name == "obd-mcp-server" else
                 [ROOT / "OBD2-mcp2/.venv/bin/python"] if name == "OBD2-mcp2" else [NODE, ROOT / "node/dist/index.js"])
        return entry == REVISIONS[name] and all(p.is_file() for p in paths)
    except (OSError, ValueError, KeyError):
        return False


def status(name):
    if not installed(name):
        return {"status": "not installed", "mode": "simulator only", "vehicle_access": False, "private_records_used": False}
    return _receipts.get(name, {"status": "installed; awaiting runtime check", "mode": "simulator only", "vehicle_access": False, "private_records_used": False})


class Rpc:
    def __init__(self, process):
        self.process, self.ident = process, 0

    async def send(self, method, params, notification=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            self.ident += 1
            message["id"] = self.ident
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        await self.process.stdin.drain()
        if notification:
            return None
        for _ in range(50):
            raw = await self.process.stdout.readline()
            if not raw or len(raw) > 262144:
                raise ValueError("Invalid upstream response")
            response = json.loads(raw)
            if response.get("id") != self.ident:
                continue
            if "error" in response or not isinstance(response.get("result"), dict):
                raise ValueError("Upstream request failed")
            return response["result"]
        raise ValueError("Upstream response limit exceeded")

    async def tool(self, name, arguments):
        data = await self.value(name, arguments)
        if not isinstance(data, dict):
            raise ValueError("Invalid upstream tool data")
        return data

    async def value(self, name, arguments):
        result = await self.send("tools/call", {"name": name, "arguments": arguments})
        if result.get("isError"):
            raise ValueError("Upstream tool failed")
        data = result.get("structuredContent")
        if data is None:
            data = json.loads(result["content"][0]["text"])
        return data


async def probe(name):
    """Execute only fixed simulator reads; never expose arbitrary MCP dispatch."""
    if name not in REVISIONS:
        raise ValueError("Unknown upstream")
    process = None
    with tempfile.TemporaryDirectory(prefix="mechanic-upstream-") as tmp:
        env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": tmp, "LANG": "C.UTF-8"}
        if name == "obd-mcp-server":
            config = Path(tmp) / "simulator.toml"
            config.write_text('[storage]\npath = "issues.sqlite3"\n[[vehicles]]\nid = "mechanic-simulator"\nname = "Synthetic acceptance vehicle"\ndriver = "simulator"\n')
            command = [str(ROOT / "python/.venv/bin/obd-mcp"), "stdio", "--config", str(config)]
        elif name == "OBD2-mcp2":
            command = [str(ROOT / "OBD2-mcp2/.venv/bin/python"), "-m", "obd_mcp.server", "--simulation"]
        else:
            command = [str(NODE), str(ROOT / "node/dist/index.js"), "--connection", "mock"]
            env["OBD2MCP_CONNECTION"] = "mock"
        try:
            async with asyncio.timeout(35):
                process = await asyncio.create_subprocess_exec(*command, cwd=tmp, env=env,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL, limit=262144)
                rpc = Rpc(process)
                await rpc.send("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "mechanic-acceptance", "version": "1"}})
                await rpc.send("notifications/initialized", {}, notification=True)
                listing = await rpc.send("tools/list", {})
                names = {t["name"] for t in listing["tools"]}
                if name == "obd-mcp-server":
                    expected = {"obd_list_vehicles", "obd_get_vehicle_status", "obd_read_standard_pids", "obd_read_dtcs", "obd_read_ecu_snapshot", "obd_open_issue", "obd_get_issue_timeline"}
                    if names != expected: raise ValueError("Tool contract changed")
                    fleet = await rpc.tool("obd_list_vehicles", {})
                    if len(fleet["vehicles"]) != 1 or fleet["vehicles"][0]["protocol"] != "simulated": raise ValueError("Simulator required")
                    args = {"vehicle_id": "mechanic-simulator"}
                    connection = await rpc.tool("obd_get_vehicle_status", args)
                    if connection["vehicle"]["protocol"] != "simulated": raise ValueError("Simulator required")
                    pids = await rpc.tool("obd_read_standard_pids", {**args, "pids": ["0105", "010C"]})
                    dtcs = await rpc.tool("obd_read_dtcs", args)
                    if len(pids["readings"]) != 2 or not all(x["source"] == "synthetic" for x in [*pids["readings"], *dtcs["dtcs"]]): raise ValueError("Synthetic provenance required")
                    verified = ["obd_list_vehicles", "obd_get_vehicle_status", "obd_read_standard_pids", "obd_read_dtcs"]
                elif name == "OBD2-mcp2":
                    expected={"get_connection_status","list_supported_sensors","read_sensor","read_dtc","clear_dtc","get_vehicle_info"}
                    if names != expected: raise ValueError("Tool contract changed")
                    connection=await rpc.tool("get_connection_status",{})
                    if connection.get("simulation") is not True or connection.get("port")!="simulation" or not connection.get("connected"):
                        raise ValueError("Simulator required")
                    sensors=await rpc.value("list_supported_sensors",{})
                    if isinstance(sensors,dict): sensors=sensors.get("result")
                    if not isinstance(sensors,list) or not {"RPM","COOLANT_TEMP"}.issubset({s["name"] for s in sensors}): raise ValueError("Sensor discovery failed")
                    readings=await rpc.value("read_sensor",{"sensors":["RPM","COOLANT_TEMP"]})
                    if isinstance(readings,dict): readings=readings.get("result")
                    if not isinstance(readings,list) or len(readings)!=2 or not all(isinstance(r.get("value"),(int,float)) and r.get("unit") for r in readings): raise ValueError("Sensor read failed")
                    dtcs=await rpc.tool("read_dtc",{})
                    if not dtcs.get("dtcs") or dtcs["count"]!=len(dtcs["dtcs"]): raise ValueError("DTC read failed")
                    info=await rpc.tool("get_vehicle_info",{})
                    if "SIMULATEDVIN00001" not in json.dumps(info): raise ValueError("Synthetic vehicle required")
                    verified=["get_connection_status","list_supported_sensors","read_sensor","read_dtc","get_vehicle_info"]
                else:
                    verified = ["read_dtcs", "read_freeze_frame", "read_live_data", "read_readiness"]
                    if len(names) != 20 or not set(verified).issubset(names): raise ValueError("Tool contract changed")
                    for tool in verified:
                        data = await rpc.tool(tool, {"pids": ["rpm", "coolant_temp"]} if tool == "read_live_data" else {})
                        if data.get("simulated") is not True: raise ValueError("Synthetic provenance required")
                return {"status": "operational — simulator verified", "mode": "simulator only", "revision": REVISIONS[name],
                        "checked_at": datetime.now(timezone.utc).isoformat(), "advertised_tool_count": len(names),
                        "verified_reads": verified, "vehicle_access": False, "private_records_used": False}
        finally:
            if process is not None and process.returncode is None:
                try: process.terminate()
                except ProcessLookupError: pass
                try: await asyncio.wait_for(process.wait(), 3)
                except TimeoutError:
                    process.kill()
                    await process.wait()


async def validate():
    async with _lock:
        async def check(name):
            if not installed(name):
                return
            try:
                _receipts[name] = await probe(name)
            except Exception:
                _receipts[name] = {"status": "runtime check failed", "mode": "simulator only", "revision": REVISIONS[name],
                    "checked_at": datetime.now(timezone.utc).isoformat(), "vehicle_access": False, "private_records_used": False}
        await asyncio.gather(*(check(name) for name in REVISIONS))
    return {name: status(name) for name in REVISIONS}

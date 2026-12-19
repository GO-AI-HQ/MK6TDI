"""Isolated, bounded offline workers; outputs never become vehicle evidence."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import tempfile

ROOT = Path("/opt/vehicle-upstreams")
WORKERS = ROOT / "workers"
REVISIONS = {
    "OpenVAG":"407d5e042cf46d55087ed4ae4e056605f2b04f08",
    "vag-blocks":"dd08cd0701b2b9319b40fb3c5005549bc392eda2",
    "PyVCDS":"45c95dc700a4aa2d46aefb6faf0a09bdb42d4a09",
    "vag-tool":"17a54b1ec729c098b0a2dc8ff7a958cb7381d058",
    "mcd-diag-rs":"3c4306121611e7baa78caecf4b89dd273719114b",
    "obdium":"d27529b1f35131c45f3955b92af00f69c82724b5",
    "vagcan":"81893f6c3d492ff670f7d0c9c7418cb46dfb4455",
}
BINARIES = {"vag-blocks":"vag-blocks-worker", "vag-tool":"kwp-worker", "mcd-diag-rs":"mcd-worker", "obdium":"obdium-worker", "vagcan":"uds-worker"}
SCOPES = {
    "OpenVAG":"API and schema checks; populated reference corpus missing",
    "vag-blocks":"Measuring-cell decoder only; desktop GUI and transport inactive",
    "PyVCDS":"Plaintext numeric label parser only; controller mappings unverified",
    "vag-tool":"KWP cell, fault and freeze-frame decoding only; BMN layouts are not verified for CJAA",
    "mcd-diag-rs":"Payload decoding against supplied plaintext schema only; manufacturer database absent",
    "obdium":"Replay of standard RPM, engine-load and coolant PID responses only; desktop GUI inactive",
    "vagcan":"Extended-data record framing only; no interpretation of controller-specific bytes; personal noncommercial use",
}
EXAMPLES = {
    "vag-blocks":{"cells":[[1,100,35],[26,10,100],[171,18,52]]},
    "PyVCDS":{"text":"010,0,Synthetic block\n010,1,Synthetic speed,RPM\n010,2,Synthetic temperature,deg C"},
    "vag-tool":{"operation":"faults","entries":[[18434,2],[16855,136]]},
    "mcd-diag-rs":{"bytes":[0,32],"structure":{"parameters":[{"long_name":"Synthetic measurement","byte_position":0,"dop":{"type":"DOP","coded_base_data_type":"A_UINT32","diag_coded_type":"STANDARD-LENGTH-TYPE","bit_length":16,"endianness":"BIG-ENDIAN","compu_category":"LINEAR","compu_scale":{"formula":"(0.0 + (x * 0.03125)) / 1.0"}}}]}},
    "obdium":{"frames":{"010C":"7E8 04 41 0C 1A F8\r", "0104":"7E8 03 41 04 80\r", "0105":"7E8 03 41 05 82\r"}},
    "vagcan":{"bytes":[1,2,5,2,3,0,0,100,0,0,0,0,0,0,113,170,187]},
    "OpenVAG":{},
}
_receipts = {}
_lock = asyncio.Lock()
_slots = asyncio.Semaphore(3)


def command(name):
    if name == "OpenVAG":
        return [str(ROOT / "OpenVAG/.venv/bin/python"), str(WORKERS / "openvag_worker.py")]
    if name == "PyVCDS":
        return ["/usr/local/bin/python", str(WORKERS / "plain_label_worker.py")]
    if name in BINARIES:
        return [str(WORKERS / "bin" / BINARIES[name])]
    raise ValueError("Unknown offline repository")


def installed(name):
    try:
        manifest=json.loads((ROOT / "manifest.json").read_text())
        return manifest[name] == REVISIONS[name] and all(Path(p).is_file() for p in command(name))
    except (OSError, ValueError, KeyError):
        return False


def status(name):
    base={"status":"not installed", "mode":"offline subset", "scope":SCOPES[name], "vehicle_access":False, "private_records_used":False}
    if installed(name):
        return _receipts.get(name, {**base,"status":"installed; awaiting runtime check"})
    return base


def validate_input(name, data):
    if name not in REVISIONS or name == "OpenVAG" or not isinstance(data, dict):
        raise ValueError("Unsupported offline operation")
    raw=json.dumps(data,allow_nan=False).encode()
    if len(raw)>60000:
        raise ValueError("Offline input exceeds 60 KB")
    nodes=0
    def visit(v, depth=0):
        nonlocal nodes
        nodes+=1
        if depth>12 or nodes>4096:
            raise ValueError("Offline structure too complex")
        if isinstance(v,dict):
            for k,x in v.items():
                if len(k)>240: raise ValueError("Field name too long")
                visit(x,depth+1)
        elif isinstance(v,list):
            for x in v: visit(x,depth+1)
    visit(data)
    if name == "mcd-diag-rs":
        # Repeating structures can expand a small schema into many rows.
        # Bound the expansion before native code allocates the output vector.
        def expanded(v):
            if isinstance(v,dict):
                repeat=256 if v.get("type") in {"STATIC-FIELD","DYNAMIC-LENGTH-FIELD","DYNAMIC-ENDMARKER-FIELD","END-OF-PDU-FIELD"} else 1
                size=1+repeat*sum(expanded(x) for x in v.values())
            elif isinstance(v,list): size=sum(expanded(x) for x in v)
            else: size=1
            if size>16000: raise ValueError("Offline schema expands beyond the preview limit")
            return size
        expanded(data.get("structure"))
    if name == "obdium":
        frames=data.get("frames")
        if not isinstance(frames,dict) or not frames or not set(frames).issubset({"010C","0104","0105"}):
            raise ValueError("Only RPM, engine-load and coolant replay is supported")
        for pid, frame in frames.items():
            # One CAN response per input. Reject malformed/truncated payloads
            # before legacy decoders that otherwise substitute missing bytes.
            if not isinstance(frame,str) or not re.fullmatch(r"7E[89A-F] (?:[0-9A-F]{2} ){2,7}[0-9A-F]{2}\r?\n?",frame):
                raise ValueError("A single spaced uppercase CAN response is required")
            parts=frame.split()
            expected=4 if pid=="010C" else 3
            if len(parts)!=expected+2 or int(parts[1],16)!=expected or parts[2:4]!=["41",pid[2:]]:
                raise ValueError("PID header or response length does not match")
    return raw


async def _execute(name, raw):
    process=None
    async with _slots:
        with tempfile.TemporaryDirectory(prefix="mechanic-offline-") as tmp:
            env={"PATH":"/usr/local/bin:/usr/bin:/bin","HOME":tmp,"LANG":"C.UTF-8"}
            try:
                async with asyncio.timeout(15):
                    process=await asyncio.create_subprocess_exec(*command(name),cwd=tmp,env=env,
                        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
                    process.stdin.write(raw)
                    await process.stdin.drain()
                    process.stdin.close()
                    output=bytearray()
                    while chunk:=await process.stdout.read(16384):
                        output.extend(chunk)
                        if len(output)>262144: raise ValueError("Offline output limit exceeded")
                    if await process.wait()!=0: raise ValueError("Offline decoder rejected this input")
                    value=json.loads(output)
                    if not isinstance(value,dict): raise ValueError("Invalid offline response")
                    return value
            finally:
                if process is not None and process.returncode is None:
                    try: process.kill()
                    except ProcessLookupError: pass
                    await process.wait()


async def run(name, data):
    raw=validate_input(name,data)
    if not installed(name): raise ValueError("Offline worker is not installed")
    result=await _execute(name,raw)
    return {"repository":name,"revision":REVISIONS[name],"scope":SCOPES[name],"result":result,
            "vehicle_applicability_verified":False,"saved_to_vehicle":False,
            "notice":"Offline preview only. Supplied labels, units and layouts remain unverified for the vehicle."}


async def probe(name):
    data=await _execute(name,json.dumps(EXAMPLES[name]).encode())
    if name=="OpenVAG":
        assert data["corpus_present"] is False and len(data["checks"])==3
    elif name=="vag-blocks":
        assert data["cells"][0]["value"]==700 and data["cells"][1]["value"]==90 and not data["cells"][2]["known"]
    elif name=="PyVCDS":
        assert len(data["fields"])==2 and data["fields"][0]["group"]==10 and data["fields"][0]["unit_claim"]=="RPM"
    elif name=="vag-tool":
        assert [x["code"] for x in data["faults"]]==["P2002","P0471"] and data["faults"][1]["intermittent"]
        group=await _execute(name,b'{"operation":"group","bytes":[1,100,35,171,18,52]}')
        assert group["cells"][0]["value"]==700 and not group["cells"][1]["known"]
        frame=await _execute(name,b'{"operation":"freeze_frame","bytes":[108,0,0,2,5,40,0,0,100]}')
        assert frame["priority"]==2 and frame["frequency"]==5 and frame["mileage_km"]==100
    elif name=="mcd-diag-rs":
        assert len(data["rows"])==1 and data["rows"][0]["value"]=="1" and not data["rows"][0]["decode_error"]
        short=await _execute(name,json.dumps({**EXAMPLES[name],"bytes":[]}).encode())
        assert short["rows"][0]["decode_error"]
    elif name=="obdium":
        assert data["readings"][0]["value"]==1726 and data["readings"][2]["value"]==90
    elif name=="vagcan":
        assert [r["record"] for r in data["records"]]==[1,2,113] and data["records"][-1]["extent"]=="ToEnd"
        short=await _execute(name,b'{"bytes":[1,2]}')
        assert short["records"][0]["extent"]=="Short"
    return {"status":"code ready — corpus missing" if name=="OpenVAG" else "operational — offline subset verified",
            "passed":True,"mode":"offline subset","scope":SCOPES[name],"revision":REVISIONS[name],
            "checked_at":datetime.now(timezone.utc).isoformat(),"vehicle_access":False,"private_records_used":False,
            "checks":data["checks"] if name=="OpenVAG" else ["fixed synthetic input and expected decoded values", "bounded isolated worker"]}


async def validate():
    async with _lock:
        async def check(name):
            if not installed(name): return
            try: _receipts[name]=await probe(name)
            except Exception:
                _receipts[name]={"status":"runtime check failed","passed":False,"mode":"offline subset","scope":SCOPES[name],
                    "checked_at":datetime.now(timezone.utc).isoformat(),"vehicle_access":False,"private_records_used":False}
        await asyncio.gather(*(check(name) for name in REVISIONS))
    return {name:status(name) for name in REVISIONS}

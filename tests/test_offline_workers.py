import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from mechanic import offline, openvag
from mechanic.api import app

AUTH=("mechanic","synthetic-test-password")


@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD",AUTH[1])
    monkeypatch.setenv("MECHANIC_DB_PATH",str(tmp_path/"records.db"))
    monkeypatch.delenv("MECHANIC_BUCKET",raising=False)
    return TestClient(app)


def test_preview_owner_boundary_and_no_vehicle_persistence(client,monkeypatch):
    token="synthetic-reader-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    calls=[]
    async def run(name,data):
        calls.append((name,data))
        return {"saved_to_vehicle":False,"vehicle_applicability_verified":False,"result":{"value":700}}
    monkeypatch.setattr(offline,"run",run)
    path="/api/integrations/offline/vag-blocks"
    assert client.post(path,json={}).status_code==401
    assert client.post(path,json={},headers={"X-Mechanic-Read-Token":token}).status_code==401
    assert client.post(path,json={},auth=AUTH,headers={"Sec-Fetch-Site":"cross-site"}).status_code==403
    assert client.post(path,content="x",auth=AUTH).status_code==415
    assert client.post(path,content="{}"*33000,auth=AUTH,headers={"Content-Type":"application/json"}).status_code==413
    assert client.post(path,content="not json",auth=AUTH,headers={"Content-Type":"application/json"}).status_code==422
    assert not calls
    assert client.post(path,json={"cells":[[1,100,35]]},auth=AUTH).json()["saved_to_vehicle"] is False
    assert calls==[("vag-blocks",{"cells":[[1,100,35]]})]
    assert client.get("/api/records",auth=AUTH).json()==[]


@pytest.mark.parametrize("data",[
    {"frames":{"22F100":"7E8 03 62 F1 00"}},
    {"frames":{"010C":"7E8 04 41 0C 1A"}},
    {"frames":{"010C":"7E8 04 41 05 1A F8"}},
    {"frames":{"010C":"7E8 04 41 0C ZZ F8"}},
])
def test_legacy_replay_rejects_wrong_headers_or_missing_bytes(data):
    with pytest.raises(ValueError): offline.validate_input("obdium",data)


def test_unknown_and_oversized_or_nested_input_rejected_before_execution():
    with pytest.raises(ValueError): offline.validate_input("shell",{})
    with pytest.raises(ValueError): offline.validate_input("OpenVAG",{})
    with pytest.raises(ValueError): offline.validate_input("PyVCDS",{"text":"x"*60001})
    nested={}
    for _ in range(20): nested={"structure":nested}
    with pytest.raises(ValueError): offline.validate_input("mcd-diag-rs",nested)
    with pytest.raises(ValueError): offline.validate_input("vag-blocks",{"cells":[float("nan")]})


def test_mismatched_manifest_cannot_reuse_offline_receipt(tmp_path,monkeypatch):
    monkeypatch.setattr(offline,"ROOT",tmp_path)
    (tmp_path/"manifest.json").write_text(json.dumps({"vag-tool":"0"*40}))
    monkeypatch.setattr(offline,"_receipts",{"vag-tool":{"passed":True}})
    assert offline.status("vag-tool")["status"]=="not installed"


def test_small_repeating_schema_cannot_expand_without_bound():
    structure={"parameters":[{"dop":{"type":"END-OF-PDU-FIELD","structure":{"parameters":[{"dop":{"type":"STATIC-FIELD","fixed_number_of_items":256,"structure":{"parameters":[]}}}]}}}]}
    with pytest.raises(ValueError,match="expands"):
        offline.validate_input("mcd-diag-rs",{"structure":structure,"bytes":[0]})


def test_remote_empty_or_invalid_corpus_never_becomes_available(monkeypatch):
    monkeypatch.delenv("OPENVAG_DB_PATH",raising=False)
    monkeypatch.setenv("OPENVAG_URL","https://example.invalid")
    monkeypatch.setattr(openvag,"_remote",lambda path:dict.fromkeys(openvag.TABLES,0))
    assert openvag.status()["status"]=="empty dataset"
    assert openvag.lookup("dtc","P2002")["data"] is None
    monkeypatch.setattr(openvag,"_remote",lambda path:{"dtc_codes":995})
    assert openvag.status()["status"]=="unavailable"


def test_offline_workers_receive_no_credentials_and_are_cleaned_up(monkeypatch):
    commands=[]
    class Input:
        def write(self,raw): pass
        async def drain(self): pass
        def close(self): pass
    class Output:
        def __init__(self): self.done=False
        async def read(self,size):
            if self.done: return b""
            self.done=True
            return b'{"cells":[]}'
    class Process:
        stdin=Input()
        stdout=Output()
        returncode=0
        async def wait(self): return 0
    async def spawn(*args,**kwargs):
        commands.append((args,kwargs))
        return Process()
    monkeypatch.setenv("MECHANIC_PASSWORD","never-pass-to-worker")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS","never-pass-to-worker")
    monkeypatch.setattr(offline.asyncio,"create_subprocess_exec",spawn)
    asyncio.run(offline._execute("vag-blocks",b'{"cells":[[1,100,35]]}'))
    args, options=commands[0]
    assert args==(str(offline.WORKERS/"bin/vag-blocks-worker"),)
    assert set(options["env"])=={"PATH","HOME","LANG"}
    assert not Path(options["cwd"]).exists()

from fastapi.testclient import TestClient
from mechanic.api import app
from mechanic.core import extract_codes, assess, normalize_code
import pytest

@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD","test-password-only")
    monkeypatch.setenv("MECHANIC_DB",str(tmp_path/"test.db"))
    monkeypatch.delenv("OPENVAG_URL",raising=False)
    return TestClient(app)

auth=("mechanic","test-password-only")

def test_auth(client):
    assert client.get("/api/records").status_code==401
    assert client.get("/",auth=auth).status_code==200

def test_records_and_assessment(client):
    payload={"kind":"scan","date":"2026-01-01","title":"Synthetic scan","notes":"P2002 P0401","confidence":"unverified"}
    assert client.post("/api/records",json=payload,auth=auth).status_code==201
    assert len(client.get("/api/records",auth=auth).json())==1
    assert "DPF" in client.get("/api/assessment",auth=auth).json()[0]["text"]

def test_invalid_telemetry(client):
    payload={"kind":"telemetry","date":"2026-01-01","title":"Pressure","value":0}
    assert client.post("/api/records",json=payload,auth=auth).status_code==422

def test_lookup(client):
    assert client.get("/api/fault/p2002",auth=auth).json()["local"]["title"]
    assert client.get("/api/fault/nope",auth=auth).status_code==422

def test_parser():
    assert extract_codes("Mileage 12345 p2002 P0401") == ["P0401","P2002"]
    assert normalize_code("01314")=="01314"

def test_no_password(client,monkeypatch):
    monkeypatch.delenv("MECHANIC_PASSWORD")
    assert client.get("/api/records",auth=auth).status_code==503

def test_read_only_token(client,monkeypatch):
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    headers={"X-Mechanic-Read-Token":token}
    assert client.get("/api/records",headers=headers).status_code==200
    assert client.get("/api/assessment",headers=headers).status_code==200
    payload={"kind":"scan","date":"2026-01-01","title":"Synthetic","notes":"P0401"}
    assert client.post("/api/records",headers=headers,json=payload).status_code==401

def test_cross_site_write(client):
    payload={"kind":"scan","date":"2026-01-01","title":"Synthetic","notes":"P0401"}
    assert client.post("/api/records",headers={"sec-fetch-site":"cross-site"},json=payload,auth=auth).status_code==403

from datetime import timedelta
import json
from fastapi.testclient import TestClient
import pytest
from mechanic.api import app
from mechanic.clock import local_date
from mechanic.core import Record
from mechanic import scans,shop_brief,procurement
from mechanic.store import save
from mechanic.vehicle import VehicleProfile

AUTH=("mechanic","synthetic-test-password")
VIN="WVWZZZ1KZDW000001"


@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD",AUTH[1])
    monkeypatch.setenv("MECHANIC_DB",str(tmp_path/"test.db"))
    monkeypatch.delenv("MECHANIC_BUCKET",raising=False)
    save(Record(kind="vehicle",date=local_date(),title="Synthetic vehicle",confidence="confirmed",
        vehicle_profile=VehicleProfile(vin=VIN,engine_code="CJAA",transmission="DQ250")))
    return TestClient(app)


def payload(text="Full scan report\nP200200\nP0401\nFault code: 01314"):
    return {"source":"OBDeleven","captured_on":str(local_date()),"text":text}


def test_code_extraction_retains_subtypes_and_ignores_odometer():
    codes=scans.decode_codes("Mileage 12345\nECU 03L997030M\nP200200 P2002 P0401\nFault code: 01314")
    assert [c["code"] for c in codes]==["01314","P0401","P2002"]
    assert codes[-1]["reported_forms"]==["P2002","P200200"]
    assert all(c["status"]=="not verified" for c in codes)


def test_import_is_deduplicated_bound_to_vehicle_and_feeds_triage(client):
    before=len(client.get("/api/records",auth=AUTH).json())
    result=client.post("/api/scans",json=payload(),auth=AUTH)
    assert result.status_code==201,result.text
    assert not result.json()["duplicate"]
    assert client.post("/api/scans",json=payload(),auth=AUTH).json()["duplicate"]
    assert len(client.get("/api/records",auth=AUTH).json())==before+1
    diagnostic=client.get("/api/diagnostics",auth=AUTH).json()
    group=next(g for g in diagnostic["components"] if g["component"]=="DPF / EGR")
    assert group["priority"]=="P1"
    assert {e["code"] for e in group["evidence"]}=={"P2002","P0401"}
    assert all(e["type"]=="imported scan code; fault status unverified" for e in group["evidence"])
    brief=client.get("/api/repair/brief",auth=AUTH).json()
    assert brief["scan"]["source"]=="OBDeleven"
    assert brief["scan"]["record_id"]==result.json()["record_id"]
    assert all(not p["purchase_ready"] for p in brief["parts"])


def test_reader_and_cross_site_cannot_import(client,monkeypatch):
    token="synthetic-reader-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    assert client.post("/api/scans",json=payload()).status_code==401
    assert client.post("/api/scans",json=payload(),headers={"X-Mechanic-Read-Token":token}).status_code==401
    assert client.post("/api/scans",json=payload(),auth=AUTH,headers={"Sec-Fetch-Site":"cross-site"}).status_code==403
    assert client.get("/api/repair/brief",headers={"X-Mechanic-Read-Token":token}).status_code==200
    assert len(client.get("/api/records",auth=AUTH).json())==1


def test_wrong_vehicle_and_future_reports_do_not_save(client):
    assert client.post("/api/scans",json=payload("VIN: WVWZZZ1KZDW000002\nP200200"),auth=AUTH).status_code==422
    body={**payload(),"captured_on":str(local_date()+timedelta(days=1))}
    assert client.post("/api/scans",json=body,auth=AUTH).status_code==422
    assert len(client.get("/api/records",auth=AUTH).json())==1


def test_no_codes_is_not_a_clean_bill_or_deleted_history(client):
    client.post("/api/scans",json=payload(),auth=AUTH)
    client.post("/api/scans",json=payload("Report: only one module could be reached"),auth=AUTH)
    brief=client.get("/api/repair/brief",auth=AUTH).json()
    assert brief["scan"]["codes"]==[]
    assert "do not prove they cleared" in brief["scan"]["note"]
    assert any(p["component"]=="DPF / EGR" for p in brief["priorities"])


def test_portable_brief_masks_vin_escapes_html_and_never_refreshes(client,monkeypatch):
    client.post("/api/scans",json=payload(),auth=AUTH)
    save(Record(kind="maintenance",date=local_date(),title="Reported service",notes="<script>alert(1)</script> "+VIN))
    async def no_network(*args):raise AssertionError("A brief must not refresh suppliers")
    monkeypatch.setattr(procurement,"refresh",no_network)
    before=client.get("/api/records",auth=AUTH).json()
    for path in ("/api/repair/brief","/api/repair/brief.txt","/api/repair/brief.html"):
        response=client.get(path,auth=AUTH)
        assert response.status_code==200,response.text
        assert VIN not in response.text
    html=client.get("/api/repair/brief.html",auth=AUTH).text
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert client.get("/api/records",auth=AUTH).json()==before


def test_stale_prices_are_not_exported_as_current(client):
    from mechanic.core import ControllerIdentity
    for module,software,hardware in [("01","03L997030M","03L907309AA"),("02","02E300062B","02E927770AL")]:
        save(Record(kind="scan",date=local_date(),title="Synthetic controller",confidence="confirmed",
            controller=ControllerIdentity(module=module,description="Synthetic",software_number=software,software_version="001",hardware_number=hardware,hardware_version="001")))
    client.post("/api/scans",json=payload(),auth=AUTH)
    source=next(s for s in procurement.SOURCES if s["family"]=="dpf")
    offer=procurement.base_offer(source)
    offer.update(item_price_cents=10000,price_status="live supplier offer",retrieved_at="2020-01-01T00:00:00+00:00",availability="in stock")
    save(Record(kind="catalog",date=local_date(),title="Synthetic old offer",notes=json.dumps({"schema_version":1,"family":"dpf","offers":[offer]})))
    brief=client.get("/api/repair/brief",auth=AUTH).json()
    part=next(p for p in brief["parts"] if p["family"]=="dpf")
    assert all(o["item_price_cents"] is None for o in part["candidates"])
    assert not part["current_quotes"]

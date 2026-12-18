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

def test_obdeleven_chart(client):
    csv="time;Engine RPM;Missing\n0;800;\n500;900;\n1000;1000;\n"
    p={"date":"2026-01-01","title":"Synthetic chart","csv":csv}
    r=client.post("/api/charts",json=p,auth=auth)
    assert r.status_code==201
    s=r.json()["summary"]
    assert s["samples"]==3 and s["sample_hz"]==2
    assert s["channels"]["Engine RPM"]["mean"]==900
    assert s["channels"]["Missing"]["mean"] is None
    assert client.post("/api/charts",json=p,auth=auth).json()["duplicate"]
    assert client.get("/api/charts/"+str(r.json()["id"]),auth=auth).json()["summary"]["samples"]==3

def test_chart_bad_timestamps(client):
    p={"date":"2026-01-01","title":"Bad chart","csv":"time;RPM\n500;800\n0;800"}
    assert client.post("/api/charts",json=p,auth=auth).status_code==422

@pytest.fixture
def reference_db(client,monkeypatch,tmp_path):
    import sqlite3
    path=tmp_path/"synthetic-reference.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE dtc_codes(id INTEGER,code TEXT,title TEXT);
        CREATE TABLE dtc_variants(id INTEGER,dtc_code_id INTEGER,subtitle TEXT,symptoms TEXT,causes TEXT,solutions TEXT,special_notes TEXT);
        CREATE TABLE components(id INTEGER,identifier TEXT,description TEXT);
        CREATE TABLE dtc_components(dtc_code_id INTEGER,component_id INTEGER);
        CREATE TABLE related_codes(dtc_code_id INTEGER,related_code TEXT);
        INSERT INTO dtc_codes VALUES(1,'16684/P0300/000768','Synthetic fixture');
        INSERT INTO dtc_codes VALUES(2,'P0301','Other synthetic fixture');
        INSERT INTO dtc_variants VALUES(1,1,'Fixture','Fixture','Fixture','Fixture',NULL);
        INSERT INTO components VALUES(1,'G99','Synthetic component');
        INSERT INTO dtc_components VALUES(1,1);
        INSERT INTO related_codes VALUES(1,'P0301');
        """)
    monkeypatch.setenv("OPENVAG_DB_PATH",str(path))
    monkeypatch.setenv("OPENVAG_DATASET_REVISION","synthetic-test-only")
    return client

def test_openvag_not_configured(client,monkeypatch):
    monkeypatch.delenv("OPENVAG_DB_PATH",raising=False)
    assert client.get("/api/integrations/openvag",auth=auth).json()["status"]=="not configured"
    assert client.get("/api/fault/P2002",auth=auth).json()["local"]
    assert client.get("/api/components/G450",auth=auth).json()["status"]=="not configured"

def test_openvag_reference(reference_db):
    c=reference_db
    s=c.get("/api/integrations/openvag",auth=auth).json()
    assert s["status"]=="available" and s["counts"]["dtc_codes"]==2
    d=c.get("/api/fault/P0300",auth=auth).json()
    assert d["upstream_status"]=="available"
    assert d["upstream"]["matches"][0]["related_codes"]==["P0301"]
    assert c.get("/api/fault/P2002",auth=auth).json()["upstream_status"]=="not found"
    assert c.get("/api/components/g99",auth=auth).json()["data"]["codes"][0]["code"]=="16684/P0300/000768"
    assert c.get("/api/components/not-valid",auth=auth).status_code==422
    assert c.get("/api/integrations/openvag").status_code==401

def test_openvag_missing_database(client,monkeypatch,tmp_path):
    monkeypatch.setenv("OPENVAG_DB_PATH",str(tmp_path/"nonexistent.db"))
    assert client.get("/api/fault/P2002",auth=auth).json()["upstream_status"]=="unavailable"
    assert not (tmp_path/"nonexistent.db").exists()

def test_new_health_route(client):
    assert client.get("/api/health").status_code==200

def test_cjaa_profile(client):
    csv="time;DPF Temperatures: Engine speed (G28);Diesel particle filter: Particle filter oil ash volume;Charge pressure control: Boost pressure (actual);Charge pressure control: Boost pressure (specified);Unknown channel\\n0;800;160;990;1000;\\n500;900;160;1020;1000;\\n".replace("\\n","\n")
    r=client.post("/api/charts",json={"date":"2026-01-01","title":"Synthetic","csv":csv},auth=auth)
    assert r.status_code==201
    p=r.json()["summary"]["profile"]
    assert p["profile_candidate"]=="cjaa" and p["mapped_channels"]==4
    assert p["paired_comparisons"]["boost"]["mean_absolute_error"]==15
    assert p["channels"][-1]["mapping"] is None

def test_dq250_profile(client):
    csv="time;Group 008: Transmission input speed (G182);Group 008: Drive shaft 1 speed (G501);Current gear\\n0;800;0;P\\n500;810;0;P\\n".replace("\\n","\n")
    r=client.post("/api/charts",json={"date":"2026-01-01","title":"Synthetic","csv":csv},auth=auth)
    p=r.json()["summary"]["profile"]
    assert p["profile_candidate"]=="dq250" and p["mapped_channels"]==3
    assert p["channels"][-1]["mapping"]["kind"]=="status"
    assert p["channels"][-1]["numeric_samples"]==0
    assert client.get("/api/profiles").status_code==401
    assert client.get("/api/profiles",auth=auth).json()["dq250"]["controller_target"] is None

def test_correlated_diagnostics(client):
    csv="time;DPF Temperatures: Engine speed (G28);Diesel particle filter: Particle filter differential pressure;Charge pressure control: Boost pressure (actual);Charge pressure control: Boost pressure (specified)\n0;800;3;990;1000\n500;900;5;;1000\n1000;1000;7;1020;1000\n"
    chart=client.post("/api/charts",json={"date":"2026-01-01","title":"Synthetic chart","csv":csv,"condition":"Synthetic low load"},auth=auth)
    assert chart.status_code==201
    for code,confidence in [("P2002","provisional"),("P0401","confirmed"),("01314","confirmed"),("P068A","invalid")]:
        r=client.post("/api/records",json={"kind":"fault","date":"2026-01-01","title":"Synthetic fault","code":code,"confidence":confidence},auth=auth)
        assert r.status_code==201
    assert client.get("/api/diagnostics").status_code==401
    result=client.get("/api/diagnostics",auth=auth).json()
    assert result["chart_count"]==1 and result["numeric_recording_samples"]==3
    assert len(result["components"])==6
    groups={g["component"]:g for g in result["components"]}
    dpf=groups["DPF / EGR"]
    assert any(e.get("code")=="P2002" and e["confidence"]=="provisional" for e in dpf["evidence"])
    assert any(e.get("parameter")=="dpf_pressure" and e["max"]==7 for e in dpf["evidence"])
    assert groups["ABS / electrical communication"]["priority"]=="P0"
    assert not any(e.get("code")=="P068A" for e in groups["ABS / electrical communication"]["evidence"])
    assert groups["DSG transmission"]["status"]=="dynamic recording unavailable"
    boost=groups["Boost / torque delivery"]["evidence"]
    assert any(e.get("type")=="paired comparison" and e["paired_samples"]==2 and e["mean_absolute_error"]==15 for e in boost)
    assert "roadworthiness" in result["disclaimer"]

def test_correlated_empty_and_read_only(client,monkeypatch):
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    h={"X-Mechanic-Read-Token":token}
    r=client.get("/api/diagnostics",headers=h)
    assert r.status_code==200 and r.json()["chart_count"]==0
    assert all(not c["evidence"] for c in r.json()["components"])
    assert client.post("/api/records",headers=h,json={"kind":"scan","date":"2026-01-01","title":"Not allowed","notes":"test"}).status_code==401

def test_remote_mcp_auth_and_tools(monkeypatch,tmp_path):
    from mechanic import mcp_server
    monkeypatch.setenv("MECHANIC_DB",str(tmp_path/"mcp.db"))
    monkeypatch.delenv("MECHANIC_BUCKET",raising=False)
    monkeypatch.setenv("MECHANIC_PASSWORD","test-password-only")
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    monkeypatch.delenv("OPENVAG_URL",raising=False)
    monkeypatch.delenv("OPENVAG_DB_PATH",raising=False)
    def reject_loopback(*args,**kwargs):
        raise AssertionError("Hosted MCP must not make an HTTP request to itself")
    monkeypatch.setattr(mcp_server.httpx,"Client",reject_loopback)
    headers={"Authorization":"Bearer "+token,"Accept":"application/json, text/event-stream","MCP-Protocol-Version":"2025-03-26"}
    with TestClient(app) as c:
        chart=c.post("/api/charts",auth=auth,json={"date":"2026-01-01","title":"Synthetic MCP chart","csv":"time;DPF Temperatures: Engine speed (G28);Diesel particle filter: Particle filter differential pressure\\n0;800;3\\n500;900;5\\n".replace("\\n","\n")})
        assert chart.status_code==201
        chart_id=chart.json()["id"]
        assert c.post("/api/records",auth=auth,json={"kind":"scan","date":"2026-01-01","title":"Synthetic MCP scan","notes":"Synthetic evidence P2002 P0401"}).status_code==201
        msg={"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"synthetic-jarvis","version":"1"}}}
        assert c.post("/mcp/",json=msg).status_code==401
        assert c.post("/mcp/",json=msg,auth=auth).status_code==401
        assert c.post("/mcp/",json=msg,headers={**headers,"Origin":"https://untrusted.example"}).status_code==403
        assert c.post("/mcp/",json=msg,headers={**headers,"Authorization":"Bearer invalid"}).status_code==401
        init=c.post("/mcp/",json=msg,headers=headers)
        assert init.status_code==200 and init.json()["result"]["serverInfo"]["name"]=="MECHANIC"
        listing=c.post("/mcp/",json={"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}},headers=headers)
        assert listing.status_code==200
        tools=listing.json()["result"]["tools"]
        assert len(tools)==11
        assert all(t["annotations"]["readOnlyHint"] and not t["annotations"]["destructiveHint"] for t in tools)
        assert "get_correlated_diagnostics" in {t["name"] for t in tools}
        result=c.post("/mcp/",json={"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_correlated_diagnostics","arguments":{}}},headers=headers)
        assert result.status_code==200
        assert not result.json()["result"].get("isError",False)
        assert "DPF / EGR" in str(result.json()["result"])
        assert "chart_count" in str(result.json()["result"])
        calls={
            "get_vehicle_health":{}, "get_latest_scan":{}, "get_service_history":{},
            "get_telemetry_history":{}, "decode_fault_code":{"code":"P2002"},
            "list_recorded_charts":{}, "analyze_recorded_chart":{"chart_id":chart_id},
            "get_openvag_status":{}, "lookup_vag_component":{"identifier":"G450"},
            "get_measurement_profiles":{},
        }
        for i,(name,args) in enumerate(calls.items(),4):
            call=c.post("/mcp/",json={"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":name,"arguments":args}},headers=headers)
            assert call.status_code==200,name
            assert not call.json()["result"].get("isError",False), (name,call.json())
        from mechanic.api import mcp_local_read
        import pytest
        with pytest.raises(ValueError):
            mcp_local_read("/api/records/delete")
        assert len(c.get("/api/records",auth=auth).json())==2
        assert c.post("/api/records",headers={"X-Mechanic-Read-Token":token},json={"kind":"scan","date":"2026-01-01","title":"not permitted","notes":"test"}).status_code==401

def test_repository_registry(client,monkeypatch):
    monkeypatch.delenv("OPENVAG_DB_PATH",raising=False)
    assert client.get("/api/integrations").status_code==401
    result=client.get("/api/integrations",auth=auth).json()
    assert len(result["repositories"])==10
    assert len({r["name"] for r in result["repositories"]})==10
    assert all(len(r["revision"])==40 and not r["upstream_code_executed"] for r in result["repositories"])
    assert result["openvag"]["status"]=="not configured"
    validated={r["name"]:r for r in result["repositories"] if r["simulator_validation"]["status"]=="passed in isolated CI"}
    assert set(validated)=={"obd-mcp-server","obd2-mcp"}
    for row in validated.values():
        evidence=row["simulator_validation"]
        assert evidence["revision"]==row["revision"]
        assert evidence["evidence_url"].startswith("https://github.com/GO-AI-HQ/MK6TDI/actions/runs/")
        assert row["runtime"]=="not connected"
        assert not evidence["vehicle_access"] and not evidence["private_records_used"]

def test_simulator_acceptance_does_not_cover_different_revision(monkeypatch):
    from mechanic import integrations
    monkeypatch.setattr(integrations.openvag,"status",lambda:{"status":"not configured"})
    monkeypatch.setattr(integrations,"SOURCES",[("obd2-mcp","0"*40,"Synthetic","reference only","Synthetic")])
    row=integrations.registry()["repositories"][0]
    assert row["simulator_validation"]["status"]=="not validated"
    assert not row["upstream_code_executed"]

def test_plaintext_label_preview(client,monkeypatch):
    data={"controller":"SYNTHETIC 001","source":"Synthetic test fixture","text":'; comment\n003,1,"Example, RPM",rpm\n003,2,Example pressure\n003,2,Conflicting label\nREDIRECT,other.lbl\n256,1,Invalid group\n003,0,Group title\n'}
    assert client.post("/api/labels/preview",json=data).status_code==401
    assert client.post("/api/labels/preview",json=data,auth=auth,headers={"sec-fetch-site":"cross-site"}).status_code==403
    result=client.post("/api/labels/preview",json=data,auth=auth)
    assert result.status_code==200
    parsed=result.json()
    assert [x["block"] for x in parsed["fields"]]==["003.1"]
    assert parsed["fields"][0]["label"]=="Example, RPM"
    assert parsed["fields"][0]["confidence"]=="unverified"
    assert parsed["conflicts"]==["003.2"]
    assert len(parsed["unsupported_lines"])==3
    assert len(parsed["sha256"])==64
    assert client.get("/api/records",auth=auth).json()==[]
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    assert client.get("/api/integrations",headers={"X-Mechanic-Read-Token":token}).status_code==200
    assert client.post("/api/labels/preview",json=data,headers={"X-Mechanic-Read-Token":token}).status_code==401
    assert client.post("/api/labels/preview",json={**data,"text":"\x00binary"},auth=auth).status_code==422

def test_expanded_performance_and_duplicate_columns(client):
    from mechanic.obdeleven import parse_chart
    from mechanic.performance import analyze
    raw="time;Fuel pressure control: High fuel pressure (actual);Fuel pressure control: High fuel pressure (specified);Fuel pressure control: High fuel pressure (actual)\n0;300;310;300\n100;500;510;500\n200;;520;\n"
    s=parse_chart(raw)
    assert s["samples"]==3 and len(s["channel_order"])==2 and len(s["duplicate_identical_labels"])==1
    assert analyze(s)["fuel_rail"]["paired_samples"]==2
    assert analyze(s)["fuel_rail"]["mean_absolute_error"]==10
    with pytest.raises(ValueError):
        parse_chart(raw.replace("300;310;300","300;310;301"))
    for title,chart in [("Rail",raw),("Actuator","time;Channel 034: Value 2;Channel 034: Value 3;Channel 120: Value 4\n0;90;91;0.7\n100;80;83;1.2\n")]:
        assert client.post("/api/charts",auth=auth,json={"date":"2026-01-01","title":title,"csv":chart}).status_code==201
    d=client.get("/api/diagnostics",auth=auth).json()
    assert d["numeric_recording_samples"]==5
    metrics={s["title"]:s["metrics"] for s in d["recording_analysis"]}
    assert metrics["Rail"]["fuel_rail"]["paired_samples"]==2
    assert metrics["Actuator"]["turbo_actuator"]["mean_absolute_error"]==2
    assert any(e.get("parameter")=="rail_actual" for c in d["components"] for e in c["evidence"])

def test_structured_controller_and_fault_correlation(client):
    controller={"module":"02","description":"Synthetic gearbox","software_number":"TEST","software_version":"1","hardware_number":"TEST","hardware_version":"1"}
    assert client.post("/api/records",auth=auth,json={"kind":"scan","date":"2026-01-01","title":"Synthetic controller","notes":"Synthetic identification","confidence":"confirmed","controller":controller}).status_code==201
    for module,code,km in [("02","P1850",12345),("03","01314",12345),("19","01314",12346)]:
        assert client.post("/api/records",auth=auth,json={"kind":"fault","date":"2026-01-01","title":"Synthetic event","code":code,"confidence":"confirmed","fault_event":{"module":module,"status":"intermittent","event_odometer_km":km,"frequency":1}}).status_code==201
    d=client.get("/api/diagnostics",auth=auth).json()
    assert d["controller_identities"]["02"]["software_number"]=="TEST"
    assert len(d["fault_event_clusters"])==1
    assert d["fault_event_clusters"][0]["modules"]==["02","03"]

def test_performance_speed_and_boost_windows():
    from mechanic.obdeleven import parse_chart
    from mechanic.performance import analyze
    b=parse_chart("time;Charge pressure control: Boost pressure (actual);Charge pressure control: Boost pressure (specified)\n0;1000;1000\n500;1100;1800\n1000;1500;1800\n1500;1750;1800\n")
    assert analyze(b)["boost_steps"]["events"][0]["observed_catchup_seconds"]==1
    d=parse_chart("time;Channel 008: Transmission input speed (G182);Channel 008: Drive shaft 2 speed (G502);Gear selected by clutches : Value 1;Gear selected by clutches : Actual current or unselected\n0;1000;1000;6;6\n500;1000;968;6;6\n1000;1000;1000;6;6\n")
    assert analyze(d)["dsg_synchronization"]["gears"][0]["within_32_rpm"]==1

def test_repair_quote_auth_and_accounting(client,monkeypatch):
    p={"date":"2026-01-01","supplier":"Synthetic shop","scope":"combined","source":"Written fixture","parts_cents":100000,"labor_cents":80000,"shipping_cents":5000,"fees_cents":2000,"tax_cents":10000,"core_deposit_cents":20000,"potential_core_refund_cents":15000,"standalone_labor_cents":100000}
    assert client.get("/api/repair").status_code==401
    assert client.post("/api/repair/quotes",json=p).status_code==401
    assert client.post("/api/repair/quotes",json=p,auth=auth,headers={"sec-fetch-site":"cross-site"}).status_code==403
    assert client.post("/api/repair/quotes",json={**p,"potential_core_refund_cents":21000},auth=auth).status_code==422
    r=client.post("/api/repair/quotes",json=p,auth=auth)
    assert r.status_code==201
    assert r.json()["cash_due_cents"]==217000
    assert r.json()["net_if_full_stated_refund_cents"]==202000
    assert r.json()["potential_overlap_saving_cents"]==20000
    assert r.json()["overlap_status"]=="unconfirmed scenario"
    assert client.post("/api/repair/quotes",json={**p,"scope":"dmf","supplier":"Different scope"},auth=auth).status_code==201
    d=client.get("/api/repair",auth=auth).json()
    assert len(d["quotes"]["by_scope"]["combined"])==1 and len(d["quotes"]["by_scope"]["dmf"])==1
    assert d["work_order"]["parts"]==[]
    assert client.get("/api/diagnostics",auth=auth).json()["repair_summary"]["catalog_applicability"]=="unverified controller applicability"
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    assert client.get("/api/repair",headers={"X-Mechanic-Read-Token":token}).status_code==200
    assert client.post("/api/repair/quotes",json=p,headers={"X-Mechanic-Read-Token":token}).status_code==401

def test_repair_plan_gates_and_evidence():
    from mechanic.repair import plan
    fixture={"controller_identities":{"01":{"software_number":"03L997030X","confidence":"confirmed"},"02":{"hardware_number":"02ETEST","confidence":"confirmed"}},"components":[{"component":"DPF / EGR","priority":"P1","evidence":[{"record_id":"synthetic-1"}]}]}
    p=plan(fixture)
    assert len(p["tasks"])==1
    assert p["tasks"][0]["evidence_ids"]==["synthetic-1"]
    assert p["parts"] and all(s["price_status"]=="quote required" for s in p["suppliers"])
    fixture["controller_identities"]["02"]["confidence"]="provisional"
    assert plan(fixture)["parts"]==[]

def test_repair_comparison_conditions(client):
    ids=[]
    for date,condition,value in [("2026-01-01","Warm idle",300),("2026-01-02","Warm idle",310),("2026-01-03","Under load",500)]:
        raw=f"time;Fuel pressure control: High fuel pressure (actual)\n0;{value}\n500;{value}\n"
        r=client.post("/api/charts",json={"date":date,"title":"Synthetic recording","condition":condition,"csv":raw},auth=auth)
        assert r.status_code==201
        ids.append(r.json()["id"])
    q=lambda a,b:client.get(f"/api/repair/compare?before_id={a}&after_id={b}",auth=auth)
    assert q(ids[0],ids[1]).json()["channels"][0]["delta"]==10
    assert q(ids[0],ids[2]).status_code==422
    assert q(ids[1],ids[0]).status_code==422

def test_rockauto_disabled_and_owner_only(client,monkeypatch):
    from mechanic import rockauto
    monkeypatch.delenv("ROCKAUTO_MCP_URL",raising=False)
    monkeypatch.delenv("ROCKAUTO_MCP_APPROVED",raising=False)
    async def no_call(*args):
        raise AssertionError("External calls forbidden while disabled")
    monkeypatch.setattr(rockauto,"_call",no_call)
    path="/api/repair/rockauto/lookup"
    p={"part_number":"DMF126"}
    assert client.get("/api/repair",auth=auth).json()["rockauto"]["status"].startswith("manual")
    assert client.post(path,json=p).status_code==401
    assert client.post(path,json=p,auth=auth,headers={"sec-fetch-site":"cross-site"}).status_code==403
    assert client.post(path,json={"part_number":"*"},auth=auth).status_code==422
    assert client.post(path,json=p,auth=auth).json()["status"]=="disabled"
    token="synthetic-test-token-"*3
    monkeypatch.setenv("MECHANIC_READ_TOKEN",token)
    assert client.post(path,json=p,headers={"X-Mechanic-Read-Token":token}).status_code==401

def test_rockauto_normalizes_discovery_without_claims(client,monkeypatch):
    import inspect
    from mcp.client.streamable_http import streamable_http_client
    from mechanic import rockauto
    assert "http_client" in inspect.signature(streamable_http_client).parameters
    monkeypatch.setenv("ROCKAUTO_MCP_URL","https://example.invalid/mcp")
    monkeypatch.setenv("ROCKAUTO_MCP_APPROVED","yes")
    async def fake(url,part):
        assert url=="https://example.invalid/mcp" and part=="DMF126"
        return [{"manufacturer":"Synthetic","partNumber":"TEST123","description":"Fixture","price":"$1",
                 "moreInfoUrl":"https://www.rockauto.com/en/moreinfo.php?pk=123","catalogUrl":"https://rockauto.com.evil.invalid/"},
                {"manufacturer":"Invalid"}]
    monkeypatch.setattr(rockauto,"_call",fake)
    result=client.post("/api/repair/rockauto/lookup",auth=auth,json={"part_number":"DMF126"}).json()
    assert result["status"]=="results" and len(result["listings"])==1
    row=result["listings"][0]
    assert row["price"] is None and row["catalog_url"] is None and row["fitment"]=="unverified candidate"
    assert row["detail_url"].startswith("https://www.rockauto.com/")
    async def failed(*args):
        raise RuntimeError("Synthetic secret")
    monkeypatch.setattr(rockauto,"_call",failed)
    result=client.post("/api/repair/rockauto/lookup",auth=auth,json={"part_number":"DMF126"}).json()
    assert result["status"]=="unavailable" and "Synthetic secret" not in str(result)

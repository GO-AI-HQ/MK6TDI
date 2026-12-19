import os
import json
import secrets
import sqlite3
from pathlib import Path
from contextlib import closing, asynccontextmanager
import httpx
from fastapi import FastAPI, Depends, HTTPException, Request, Header
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, HTMLResponse
from mechanic.mcp_server import mcp, set_local_reader
from mechanic.core import Record, FAULTS, normalize_code, assess
from mechanic.store import records, save
from mechanic.obdeleven import parse_chart
from mechanic import openvag, repair, rockauto, procurement, vehicle, costing, maintenance, upstreams, label_bundle, offline, scans, shop_brief
from mechanic.integrations import registry
from mechanic.labels import preview_labels
from mechanic.profiles import PROFILES
from mechanic.diagnostics import correlate
from pydantic import BaseModel, Field
from datetime import date, datetime, timezone

mcp_http = mcp.streamable_http_app()

@asynccontextmanager
async def lifespan(app):
    set_local_reader(mcp_local_read)
    try:
        await upstreams.validate()
        await offline.validate()
        async with mcp.session_manager.run():
            yield
    finally:
        set_local_reader(None)

app = FastAPI(title="MECHANIC", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
security = HTTPBasic(auto_error=False)
STATIC = Path(__file__).resolve().parent.parent / "web"

def authenticate(credentials: HTTPBasicCredentials | None = Depends(security)):
    user = os.getenv("MECHANIC_USER", "mechanic")
    password = os.getenv("MECHANIC_PASSWORD", "")
    if len(password) < 12:
        raise HTTPException(503, "Configure a password of at least 12 characters")
    if credentials is None:
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate":"Basic"})
    user_ok = secrets.compare_digest(credentials.username.encode(), user.encode())
    password_ok = secrets.compare_digest(credentials.password.encode(), password.encode())
    if not (user_ok and password_ok):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate":"Basic"})
    return user

def read_access(credentials: HTTPBasicCredentials | None = Depends(security), x_mechanic_read_token: str | None = Header(default=None)):
    token = os.getenv("MECHANIC_READ_TOKEN", "")
    if token and len(token) >= 32 and x_mechanic_read_token and secrets.compare_digest(token.encode(), x_mechanic_read_token.encode()):
        return "reader"
    return authenticate(credentials)

@app.get("/api/health")
@app.get("/healthz")
def healthz():
    return {"status":"ok", "storage":"cloud" if os.getenv("MECHANIC_BUCKET") else "local"}

@app.middleware("http")
async def headers(request, call_next):
    if request.url.path == "/mcp" or request.url.path.startswith("/mcp/"):
        token = os.getenv("MECHANIC_READ_TOKEN", "")
        authorization = request.headers.get("authorization", "")
        provided = authorization[7:] if authorization.startswith("Bearer ") else ""
        # Do not accept browser-origin requests or dashboard Basic credentials here.
        if request.headers.get("origin"):
            return JSONResponse({"detail":"Browser origin not allowed"}, status_code=403, headers={"Cache-Control":"no-store"})
        if len(token) < 32 or not provided or not secrets.compare_digest(token.encode(), provided.encode()):
            return JSONResponse({"detail":"Unauthorized"},status_code=401,headers={"WWW-Authenticate":"Bearer","Cache-Control":"no-store"})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' https://cascadegerman.com https://www.idparts.com https://www.fcpeuro.com https://www.europaparts.com https://teamvehicle.com https://assets.fcpeuro.com https://cdn.shopify.com; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

@app.get("/", dependencies=[Depends(authenticate)])
def index():
    return FileResponse(STATIC / "index.html")

@app.get("/app.js", dependencies=[Depends(authenticate)])
def js():
    return FileResponse(STATIC / "app.js", media_type="application/javascript")

@app.get("/style.css", dependencies=[Depends(authenticate)])
def css():
    return FileResponse(STATIC / "style.css", media_type="text/css")

@app.get("/catalog.js", dependencies=[Depends(authenticate)])
def catalog_js():
    return FileResponse(STATIC / "catalog.js", media_type="application/javascript")

@app.get("/workbench.js", dependencies=[Depends(authenticate)])
def workbench_js():
    return FileResponse(STATIC / "workbench.js", media_type="application/javascript")

@app.get("/brief.js", dependencies=[Depends(authenticate)])
def shop_brief_js():
    return FileResponse(STATIC / "brief.js", media_type="application/javascript")

@app.get("/api/records", dependencies=[Depends(read_access)])
def list_records():
    return records()

@app.post("/api/records", status_code=201, dependencies=[Depends(authenticate)])
def add_record(record: Record, request: Request):
    if record.kind in ("vehicle", "catalog", "fitment", "costquote") or record.service_event is not None or record.scan_capture is not None:
        raise HTTPException(422, "Use the dedicated vehicle or procurement endpoint")
    if request.headers.get('content-type', '').split(';')[0].lower() != 'application/json':
        raise HTTPException(415, 'JSON required')
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(403, 'Cross-site writes forbidden')
    if record.kind == "fault":
        try:
            record.code = normalize_code(record.code or "")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    if record.kind == "telemetry" and (record.value is None or not record.unit or not record.condition):
        raise HTTPException(422, "Telemetry requires value, unit and operating condition")
    if record.kind == "scan" and not record.notes.strip():
        raise HTTPException(422, "Paste or import scan text")
    return save(record)

@app.get("/api/assessment", dependencies=[Depends(read_access)])
def assessment():
    return assess(records())

@app.get("/api/fault/{code}", dependencies=[Depends(read_access)])
def lookup(code: str):
    try:
        code = normalize_code(code)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    upstream = openvag.lookup("dtc", code)
    return {"code":code,"local":FAULTS.get(code),"upstream":upstream["data"],"upstream_status":upstream["status"],
            "upstream_source":upstream["source"],"upstream_caution":upstream["caution"]}

@app.get("/api/integrations/openvag", dependencies=[Depends(read_access)])
def openvag_status():
    return openvag.status()

@app.get("/api/components/{identifier}", dependencies=[Depends(read_access)])
def component(identifier: str):
    try:
        return openvag.lookup("components", identifier)
    except ValueError as exc:
        raise HTTPException(422,str(exc))


class ChartImport(BaseModel):
    date: date
    title: str = Field(min_length=1,max_length=160)
    mileage: int | None = Field(default=None,ge=0,le=2000000)
    condition: str = Field(default="",max_length=300)
    csv: str = Field(min_length=1,max_length=50000)

@app.post("/api/charts",status_code=201,dependencies=[Depends(authenticate)])
def import_chart(payload: ChartImport, request: Request):
    if request.headers.get("content-type","").split(";")[0].lower() != "application/json":
        raise HTTPException(415,"JSON required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403,"Cross-site writes forbidden")
    try:
        summary = parse_chart(payload.csv)
    except ValueError as exc:
        raise HTTPException(422,str(exc))
    existing = next((r for r in records() if r["kind"]=="chart" and r["notes"]==payload.csv),None)
    record = existing or save(Record(kind="chart", date=payload.date,title=payload.title,mileage=payload.mileage,
                       condition=payload.condition,notes=payload.csv,confidence="provisional"))
    return {"id":record["id"],"duplicate":existing is not None,"summary":summary}

@app.get("/api/charts",dependencies=[Depends(read_access)])
def list_charts():
    return [{k:v for k,v in r.items() if k!="notes"} for r in records() if r["kind"]=="chart"]

@app.get("/api/charts/{chart_id}",dependencies=[Depends(read_access)])
def chart_detail(chart_id:int):
    record=next((r for r in records() if r["kind"]=="chart" and r["id"]==chart_id),None)
    if not record:
        raise HTTPException(404,"Chart not found")
    return {"record":{k:v for k,v in record.items() if k!="notes"},"summary":parse_chart(record["notes"])}

@app.get("/api/profiles", dependencies=[Depends(read_access)])
def measurement_profiles():
    info=label_bundle.summary(correlate(records()).get("controller_identities",{}))
    return {key:{**value,"label_bundle":{**{k:v for k,v in info.items() if k!="packs"},
                  "application":next(p for p in info["packs"] if p["id"]==key)}} for key,value in PROFILES.items()}

@app.get("/api/labels/bundle", dependencies=[Depends(read_access)])
def download_controller_labels():
    return JSONResponse(label_bundle.bundle(correlate(records()).get("controller_identities",{})),
                        headers={"Content-Disposition":'attachment; filename="mechanic-controller-labels.json"'})

@app.get("/api/diagnostics", dependencies=[Depends(read_access)])
def diagnostic_intelligence():
    rows=records()
    result=correlate(rows)
    work=repair.plan(result)
    summary={"tasks":[{k:t[k] for k in ("priority","title","authorization")} for t in work["tasks"]],"catalog_applicability":work["catalog_applicability"],"caution":work["caution"]}
    profile=vehicle.identity(rows,result)
    # Additive extension of JARVIS's existing allowlisted diagnostics tool.
    # Reading a brief never triggers supplier requests or simulator execution.
    catalogs=[]
    for family in procurement.FAMILIES:
        data=procurement.catalog(rows,profile,result,family)
        catalogs.append({k:data[k] for k in ("family","category","offers","recommendation","refreshed_at","quality_policy")})
    brief={"schema_version":1,"vehicle":{k:profile[k] for k in ("year","make","model","engine_code","transmission","catalog_supported","current_mileage","mileage_date")},
           "parts":catalogs,"complete_costs":{f:costing.compare(rows,profile,f) for f in procurement.FAMILIES},
           "maintenance":maintenance.roadmap(rows,profile,result),"integrations":registry(),"rockauto":rockauto.status(rows),
           "rules":"Stored vehicle evidence only. Check offer timestamps, unknown costs and supplier VIN fitment. Simulator acceptance is infrastructure status, never vehicle evidence. No purchase, repair or vehicle command is authorized by this brief."}
    return {"repair_summary":summary,"decision_brief":brief,**result}

@app.get("/api/integrations", dependencies=[Depends(read_access)])
def repository_registry():
    return registry()

@app.post("/api/integrations/validate", dependencies=[Depends(authenticate)])
async def validate_runtime_adapters(request: Request):
    owner_json(request)
    await upstreams.validate()
    await offline.validate()
    return registry()

@app.post("/api/integrations/offline/{repository}", dependencies=[Depends(authenticate)])
async def offline_repository_preview(repository: str, request: Request):
    owner_json(request)
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>65000:
            raise HTTPException(status_code=413, detail="Offline input exceeds 60 KB")
    try:
        data=json.loads(raw)
        return await offline.run(repository,data)
    except (ValueError, TypeError, KeyError, TimeoutError, OSError):
        raise HTTPException(status_code=422, detail="Offline input could not be decoded. Check the example, supported format and worker status.") from None

class LabelPreview(BaseModel):
    controller: str = Field(min_length=3,max_length=80)
    source: str = Field(min_length=1,max_length=240)
    text: str = Field(min_length=1,max_length=50000)

@app.post("/api/labels/preview", dependencies=[Depends(authenticate)])
def label_preview(payload: LabelPreview, request: Request):
    if request.headers.get("content-type","").split(";")[0].lower() != "application/json":
        raise HTTPException(415,"JSON required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403,"Cross-site requests forbidden")
    try:
        return preview_labels(payload.text,payload.controller,payload.source)
    except ValueError as exc:
        raise HTTPException(422,str(exc))

@app.get("/api/repair",dependencies=[Depends(read_access)])
def repair_command():
    rows=records()
    return {"work_order":repair.plan(correlate(rows)),"quotes":repair.quote_groups(rows),"rockauto":rockauto.status()}

@app.post("/api/repair/quotes",status_code=201,dependencies=[Depends(authenticate)])
def save_repair_quote(payload: repair.RepairQuote, request: Request):
    if request.headers.get("content-type","").split(";")[0].lower() != "application/json":
        raise HTTPException(415,"JSON required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403,"Cross-site requests forbidden")
    result=save(Record(kind="quote",date=payload.date,title=("Repair quote — "+payload.supplier)[:160],
        notes=payload.notes,confidence="provisional",repair_quote=payload))
    return {"record_id":str(result["id"]),**repair.quote_totals(payload)}

@app.get("/api/repair/compare",dependencies=[Depends(read_access)])
def compare_repair_recordings(before_id:int,after_id:int):
    found={r["id"]:r for r in records() if r["kind"]=="chart" and r["id"] in (before_id,after_id)}
    if before_id not in found or after_id not in found:
        raise HTTPException(404,"Recording not found")
    try:
        return repair.compare_recordings(found[before_id],found[after_id])
    except ValueError as exc:
        raise HTTPException(422,str(exc))

class RockAutoLookup(BaseModel):
    part_number: str = Field(min_length=1,max_length=30)

@app.post("/api/repair/rockauto/lookup",dependencies=[Depends(authenticate)])
async def rockauto_lookup(payload: RockAutoLookup, request: Request):
    if request.headers.get("content-type","").split(";")[0].lower() != "application/json":
        raise HTTPException(415,"JSON required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403,"Cross-site requests forbidden")
    try:
        result = await rockauto.lookup(payload.part_number)
        if result["status"] != "disabled":
            save(Record(kind="catalog",date=date.today(),title="RockAuto connectivity receipt",confidence="confirmed",
                        notes=json.dumps({"provider":"RockAuto","endpoint_key":rockauto.endpoint_key(),"checked_at":datetime.now(timezone.utc).isoformat(),"result":result})))
        return result
    except ValueError as exc:
        raise HTTPException(422,str(exc))


def owner_json(request):
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        raise HTTPException(415, "JSON required")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site requests forbidden")


def procurement_context():
    rows = records()
    diagnostic = correlate(rows)
    return rows, diagnostic, vehicle.identity(rows, diagnostic)


@app.get("/api/repair/brief", dependencies=[Depends(read_access)])
def workshop_brief():
    rows,diagnostic,profile=procurement_context()
    return shop_brief.build(rows,profile,diagnostic)


@app.get("/api/repair/brief.txt", dependencies=[Depends(read_access)])
def workshop_brief_text():
    return PlainTextResponse(shop_brief.text(workshop_brief()),headers={"Content-Disposition":'attachment; filename="mechanic-workshop-request.txt"'})


@app.get("/api/repair/brief.html", dependencies=[Depends(read_access)])
def workshop_brief_html():
    return HTMLResponse(shop_brief.html(workshop_brief()),headers={"Content-Disposition":'attachment; filename="mechanic-workshop-request.html"'})


@app.post("/api/scans", dependencies=[Depends(authenticate)],status_code=201)
def import_scan_report(payload: scans.ScanInput,request:Request):
    owner_json(request)
    rows,diagnostic,profile=procurement_context()
    if not profile["vin"] or not profile["profile_saved"] or not profile["catalog_supported"]:
        raise HTTPException(422,"Save and resolve the vehicle profile before importing a scan report")
    import re
    vins=set(re.findall(r"\bVIN\s*[:=]\s*([A-HJ-NPR-Z0-9]{17})\b",payload.text.upper()))
    if any(vin!=profile["vin"] for vin in vins):
        raise HTTPException(422,"The report VIN differs from the saved vehicle")
    capture=scans.ScanCapture(source=payload.source,captured_on=payload.captured_on,vehicle_key=profile["vehicle_key"])
    existing=next((r for r in rows if r.get("confidence")!="invalid" and r.get("scan_capture")==capture.model_dump(mode="json") and r.get("notes")==payload.text and r.get("mileage")==payload.mileage),None)
    result=existing or save(Record(kind="scan",date=payload.captured_on,mileage=payload.mileage,title=payload.source+" scan report",notes=payload.text,confidence="provisional",scan_capture=capture))
    return {"record_id":str(result["id"]),"duplicate":existing is not None,"codes":scans.decode_codes(payload.text),
            "notice":"Report saved. Extracted codes are not confirmed component failures or proof of current fault status."}


@app.get("/api/vehicle", dependencies=[Depends(read_access)])
def vehicle_identity():
    return procurement_context()[2]


@app.put("/api/vehicle", dependencies=[Depends(authenticate)])
async def save_vehicle_profile(payload: vehicle.VehicleProfile, request: Request):
    owner_json(request)
    existing = procurement_context()[2]
    if payload.goal_start_mileage is None:
        payload.goal_start_mileage = existing.get("goal_start_mileage") if existing.get("goal_start_mileage") is not None else existing.get("current_mileage")
    if existing["profile_saved"] and all(existing[key] == value for key, value in payload.model_dump().items()):
        return existing
    same_identity = all(existing.get(k) == getattr(payload, k) for k in ("vin", "year", "make", "model"))
    decoded = existing["vin_decode"] if same_identity and existing["vin_decode"].get("status") == "basic identity matched" else await vehicle.decode_identity(payload)
    if decoded["status"] == "identity conflict; review needed":
        raise HTTPException(422, "VIN basic identity conflicts with the saved vehicle; check year, make, model and fuel type")
    save(Record(kind="vehicle", date=date.today(), title="Private vehicle profile",
                confidence="confirmed", vehicle_profile=payload, notes=json.dumps(decoded)))
    return vehicle_identity()


@app.get("/api/procurement", dependencies=[Depends(read_access)])
def procurement_catalog(family: str = "dmf"):
    rows, diagnostic, profile = procurement_context()
    try:
        return catalog_response(rows, profile, diagnostic, family)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


class CatalogRefresh(BaseModel):
    family: str = Field(default="dmf", min_length=1, max_length=10)


def catalog_response(rows, profile, diagnostic, family):
    result = procurement.catalog(rows, profile, diagnostic, family)
    result["cost_comparison"] = costing.compare(rows, profile, family)
    result["care_plan"] = maintenance.roadmap(rows, profile, diagnostic)
    return result


@app.post("/api/procurement/refresh", dependencies=[Depends(authenticate)])
async def refresh_procurement(payload: CatalogRefresh, request: Request):
    owner_json(request)
    rows, diagnostic, profile = procurement_context()
    if not profile["catalog_supported"]:
        raise HTTPException(422, "Resolve the vehicle engine/transmission profile before supplier requests")
    try:
        current = catalog_response(rows, profile, diagnostic, payload.family)
        # A fresh snapshot is reusable; explicit UI refresh never silently fans out on every page load.
        if current["offers"] and any(o["live"] for o in current["offers"]):
            return {**current, "cache_used": True}
        snapshot = await procurement.refresh(payload.family)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    saved = save(Record(kind="catalog", date=date.today(), title="Supplier offers: " + payload.family,
                        notes=json.dumps(snapshot), confidence="confirmed"))
    return {**catalog_response([saved, *rows], profile, diagnostic, payload.family), "cache_used": False}


class FitmentConfirmation(BaseModel):
    source_id: str = Field(min_length=1, max_length=60)
    reference: str = Field(min_length=5, max_length=500)
    confirmation_date: date
    oe_reference: str = Field(default="", max_length=100)
    supersession_reference: str = Field(default="", max_length=500)


@app.post("/api/procurement/fitment", dependencies=[Depends(authenticate)])
def confirm_part_fitment(payload: FitmentConfirmation, request: Request):
    owner_json(request)
    rows, diagnostic, profile = procurement_context()
    if not profile["vin"] or not profile["profile_saved"] or not profile["catalog_supported"]:
        raise HTTPException(422, "Save the vehicle VIN and resolve its application first")
    item = next((s for s in procurement.SOURCES if s["id"] == payload.source_id), None)
    if not item or payload.confirmation_date > date.today():
        raise HTTPException(422, "Choose a listed source and a valid confirmation date")
    import re
    oe = re.sub(r"[\s-]", "", payload.oe_reference.upper())
    if oe and not re.fullmatch(r"[A-Z0-9]{5,30}", oe):
        raise HTTPException(422, "Enter the exact OE part reference")
    expected = procurement.FAMILIES[item["family"]]["oe"]
    if oe and oe not in expected and len(payload.supersession_reference.strip()) < 5:
        raise HTTPException(422, "A different OE reference requires a documented supersession/application confirmation")
    evidence = {"source_id": item["id"], "part_number": item["part_number"],
                "vehicle_key": profile["vehicle_key"], "supplier": item["supplier"], "reference": payload.reference,
                "oe_reference": oe, "supersession_reference": payload.supersession_reference}
    save(Record(kind="fitment", date=payload.confirmation_date, title="Supplier fitment confirmation",
                notes=json.dumps(evidence), confidence="confirmed"))
    return catalog_response(records(), profile, diagnostic, item["family"])


@app.post("/api/procurement/quotes", dependencies=[Depends(authenticate)], status_code=201)
def save_complete_cost_quote(payload: costing.CostQuoteInput, request: Request):
    owner_json(request)
    rows, diagnostic, profile = procurement_context()
    if not profile["profile_saved"] or not profile["vin"] or not profile["catalog_supported"]:
        raise HTTPException(422, "Save the supported vehicle VIN before recording a parts quote")
    source = next((s for s in procurement.SOURCES if s["id"] == payload.source_id), None)
    if not source:
        raise HTTPException(422, "Choose a reviewed supplier part")
    result = procurement.catalog(rows, profile, diagnostic, source["family"])
    offer = next(o for o in result["offers"] if o["source_id"] == payload.source_id)
    frozen = costing.freeze(payload, offer, profile)
    duplicate = next((r for r in rows if r.get("kind") == "costquote" and r.get("confidence") != "invalid" and r.get("cost_quote") == frozen.model_dump(mode="json")), None)
    if not duplicate:
        saved = save(Record(kind="costquote", date=payload.observed_on, title="Cost comparison: " + source["supplier"],
                            confidence="confirmed", cost_quote=frozen))
        rows = [saved, *rows]
    return {**catalog_response(rows, profile, diagnostic, source["family"]), "duplicate": duplicate is not None}


@app.get("/api/maintenance/roadmap", dependencies=[Depends(read_access)])
def maintenance_roadmap():
    rows, diagnostic, profile = procurement_context()
    return maintenance.roadmap(rows, profile, diagnostic)


@app.post("/api/maintenance/services", dependencies=[Depends(authenticate)], status_code=201)
def record_completed_service(payload: maintenance.ServiceInput, request: Request):
    owner_json(request)
    rows, diagnostic, profile = procurement_context()
    if not profile["profile_saved"] or not profile["vin"] or not profile["catalog_supported"]:
        raise HTTPException(422, "Save the supported vehicle VIN before assigning service history")
    if (payload.mileage is not None and profile["current_mileage"] is not None and profile["mileage_date"]
            and payload.completed_on.isoformat() > profile["mileage_date"] and payload.mileage < profile["current_mileage"]):
        raise HTTPException(422, "Service mileage is below an earlier recorded odometer; check the completion date and units")
    event = maintenance.ServiceEvent(**payload.model_dump(), vehicle_key=profile["vehicle_key"])
    duplicate = next((r for r in rows if r.get("kind") == "maintenance" and r.get("confidence") != "invalid" and r.get("service_event") == event.model_dump(mode="json")), None)
    if not duplicate:
        label = maintenance.SERVICES.get(payload.item, {"label": "DPF replacement"})["label"]
        save(Record(kind="maintenance", date=payload.completed_on, mileage=payload.mileage, title=label,
                    confidence="confirmed" if payload.evidence_quality == "documented" else "provisional",
                    notes=payload.reference, service_event=event))
    return {**maintenance_roadmap(), "duplicate": duplicate is not None}

def mcp_local_read(path):
    """Explicit internal read allowlist; never dispatch writes or arbitrary URLs.
    Hosted calls reach this only through the bearer-authenticated MCP transport.
    """
    readers = {
        "/api/records": list_records,
        "/api/assessment": assessment,
        "/api/charts": list_charts,
        "/api/profiles": measurement_profiles,
        "/api/diagnostics": diagnostic_intelligence,
        "/api/integrations/openvag": openvag_status,
    }
    if path in readers:
        return readers[path]()
    for prefix, reader in (("/api/fault/", lookup), ("/api/components/", component),
                           ("/api/charts/", chart_detail)):
        if path.startswith(prefix):
            identifier = path[len(prefix):]
            if "/" in identifier or not identifier:
                break
            return reader(int(identifier) if prefix == "/api/charts/" else identifier)
    raise ValueError("Unsupported read operation")

# Streamable HTTP MCP uses a separate bearer token; legacy stdio remains supported.
app.mount("/mcp", mcp_http)

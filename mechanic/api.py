import os
import json
import secrets
import sqlite3
from pathlib import Path
from contextlib import closing
import httpx
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse
from mechanic.core import Record, FAULTS, normalize_code, extract_codes, assess

app = FastAPI(title="MECHANIC", docs_url=None, redoc_url=None, openapi_url=None)
security = HTTPBasic()
STATIC = Path(__file__).resolve().parent.parent / "web"

def authenticate(credentials: HTTPBasicCredentials = Depends(security)):
    user = os.getenv("MECHANIC_USER", "mechanic")
    password = os.getenv("MECHANIC_PASSWORD", "")
    if len(password) < 12:
        raise HTTPException(503, "Configure a password of at least 12 characters")
    user_ok = secrets.compare_digest(credentials.username.encode(), user.encode())
    password_ok = secrets.compare_digest(credentials.password.encode(), password.encode())
    if not (user_ok and password_ok):
        raise HTTPException(401, "Unauthorized", headers={"WWW-Authenticate":"Basic"})
    return user

def db():
    path = Path(os.getenv("MECHANIC_DB", "data/mechanic.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    return conn

def records():
    with closing(db()) as conn:
        return [{"id":row[0], **json.loads(row[1])} for row in conn.execute("SELECT id,payload FROM records ORDER BY id DESC")]

@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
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

@app.get("/api/records", dependencies=[Depends(authenticate)])
def list_records():
    return records()

@app.post("/api/records", status_code=201, dependencies=[Depends(authenticate)])
def add_record(record: Record):
    if record.kind == "fault":
        try:
            record.code = normalize_code(record.code or "")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    if record.kind == "telemetry" and (record.value is None or not record.unit or not record.condition):
        raise HTTPException(422, "Telemetry requires value, unit and operating condition")
    if record.kind == "scan" and not record.notes.strip():
        raise HTTPException(422, "Paste or import scan text")
    with closing(db()) as conn, conn:
        cursor = conn.execute("INSERT INTO records(payload) VALUES (?)", (record.model_dump_json(),))
        return {"id":cursor.lastrowid, **record.model_dump(mode="json")}

@app.get("/api/assessment", dependencies=[Depends(authenticate)])
def assessment():
    return assess(records())

@app.get("/api/fault/{code}", dependencies=[Depends(authenticate)])
def lookup(code: str):
    try:
        code = normalize_code(code)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    result = {"code":code, "local":FAULTS.get(code), "upstream":None, "upstream_status":"not configured"}
    base = os.getenv("OPENVAG_URL")
    if base:
        try:
            with httpx.Client(timeout=4, follow_redirects=False) as client:
                response = client.get(base.rstrip("/") + "/api/v1/dtc/" + code)
                response.raise_for_status()
                result["upstream"] = response.json()
                result["upstream_status"] = "available"
        except (httpx.HTTPError, ValueError):
            result["upstream_status"] = "unavailable"
    return result

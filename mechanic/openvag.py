"""Read-only integration for an authorized OpenVAG SQLite snapshot or trusted API."""
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
import httpx

SOURCE = "https://github.com/GO-AI-HQ/OpenVAG"
SCHEMA_REVISION = "407d5e042cf46d55087ed4ae4e056605f2b04f08"
TABLES = ("dtc_codes", "dtc_variants", "components", "dtc_components", "related_codes")

def _db():
    path = Path(os.environ["OPENVAG_DB_PATH"]).resolve()
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    conn.execute("PRAGMA trusted_schema=OFF")
    return conn

def _remote(path):
    base = os.environ["OPENVAG_URL"].rstrip("/")
    p = urlsplit(base)
    if p.username or p.password or p.query or p.fragment:
        raise ValueError("Invalid OpenVAG endpoint")
    if not (p.scheme == "https" and p.hostname or p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost")):
        raise ValueError("OpenVAG endpoint requires HTTPS or localhost")
    with httpx.Client(timeout=4, follow_redirects=False) as client:
        response = client.get(base + path)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("Unexpected OpenVAG response")
        return result

def status():
    out = {"source":SOURCE, "schema_revision":SCHEMA_REVISION, "status":"not configured",
           "mode":None, "counts":None, "dataset_revision":os.getenv("OPENVAG_DATASET_REVISION")}
    try:
        if os.getenv("OPENVAG_DB_PATH"):
            out["mode"]="sqlite"
            with closing(_db()) as db:
                counts={t:db.execute("SELECT COUNT(*) FROM "+t).fetchone()[0] for t in TABLES}
            out.update(status="available" if counts["dtc_codes"] and counts["dtc_variants"] else "empty dataset", counts=counts)
        elif os.getenv("OPENVAG_URL"):
            out["mode"]="http"
            counts=_remote("/api/v1/stats")
            if not isinstance(counts,dict) or any(type(counts.get(t)) is not int or counts[t]<0 for t in TABLES):
                raise ValueError("Invalid OpenVAG coverage counts")
            out.update(status="available" if counts["dtc_codes"] and counts["dtc_variants"] else "empty dataset", counts=counts)
    except (sqlite3.Error, OSError, httpx.HTTPError, ValueError):
        out["status"]="unavailable"
    return out

def _rows(db, query, args=()):
    return [dict(row) for row in db.execute(query,args)]

def _dtc(db, code):
    # Match exact slash-delimited aliases, not substrings. Preserve ambiguous titles.
    matches=_rows(db, "SELECT id,code,title FROM dtc_codes WHERE upper(code)=? OR instr('/'||upper(code)||'/',?)>0 ORDER BY code,title LIMIT 100", (code,"/"+code+"/"))
    for r in matches:
        ident=r["id"]
        r["variants"]=_rows(db,"SELECT subtitle,symptoms,causes,solutions,special_notes FROM dtc_variants WHERE dtc_code_id=? ORDER BY id",(ident,))
        r["components"]=_rows(db,"SELECT c.identifier,c.description FROM components c JOIN dtc_components x ON c.id=x.component_id WHERE x.dtc_code_id=? ORDER BY c.identifier",(ident,))
        r["related_codes"]=[x["related_code"] for x in _rows(db,"SELECT related_code FROM related_codes WHERE dtc_code_id=? ORDER BY related_code",(ident,))]
    return {"matches":matches} if matches else None

def _component(db, identifier):
    rows=_rows(db,"SELECT id,identifier,description FROM components WHERE upper(identifier)=?",(identifier,))
    if not rows:
        return None
    row=rows[0]
    row["codes"]=_rows(db,"SELECT d.code,d.title FROM dtc_codes d JOIN dtc_components x ON d.id=x.dtc_code_id WHERE x.component_id=? ORDER BY d.code,d.title LIMIT 250",(row["id"],))
    return row

def lookup(kind, identifier):
    if kind not in ("dtc","components"):
        raise ValueError("Invalid lookup kind")
    identifier=identifier.strip().upper()
    if kind=="dtc" and not re.fullmatch(r"(?:[PBCU][0-9A-F]{4}|[0-9]{5})",identifier):
        raise ValueError("Invalid DTC")
    if kind=="components" and not re.fullmatch(r"[A-Z][0-9]{1,5}",identifier):
        raise ValueError("Invalid component identifier")
    st=status()
    out={"source":SOURCE,"schema_revision":SCHEMA_REVISION,"dataset_revision":st["dataset_revision"],
         "status":st["status"],"data":None,
         "caution":"Reference data only; confirm vehicle applicability and fault subtype. Not a repair authorization or safety clearance."}
    if st["status"]!="available":
        return out
    try:
        if st["mode"]=="sqlite":
            with closing(_db()) as db:
                data=_dtc(db,identifier) if kind=="dtc" else _component(db,identifier)
        else:
            data=_remote("/api/v1/"+kind+"/"+identifier)
        out.update(status="available" if data is not None else "not found",data=data)
    except (sqlite3.Error,OSError,httpx.HTTPError,ValueError):
        out["status"]="unavailable"
    return out

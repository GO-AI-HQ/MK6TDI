"""Durable record storage: SQLite locally, private GCS in cloud."""
import json
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path

def db():
    path = Path(os.getenv("MECHANIC_DB", "data/mechanic.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    return conn

def bucket():
    from google.cloud import storage
    return storage.Client().bucket(os.environ["MECHANIC_BUCKET"])

def records():
    if os.getenv("MECHANIC_BUCKET"):
        b = bucket()
        return sorted([json.loads(obj.download_as_text()) for obj in b.list_blobs(prefix="records/") if obj.name.endswith(".json")], key=lambda x:x["id"], reverse=True)
    with closing(db()) as conn:
        return [{"id":row[0], **json.loads(row[1])} for row in conn.execute("SELECT id,payload FROM records ORDER BY id DESC")]

def save(record):
    payload = record.model_dump(mode="json")
    if os.getenv("MECHANIC_BUCKET"):
        from google.api_core.exceptions import PreconditionFailed
        b = bucket()
        for _ in range(5):
            ident = time.time_ns() // 1000000 * 1000 + secrets.randbelow(1000)
            result = {"id":ident, **payload}
            try:
                b.blob(f"records/{ident}.json").upload_from_string(json.dumps(result), content_type="application/json", if_generation_match=0)
                return result
            except PreconditionFailed:
                continue
        raise RuntimeError("Record identifier collision")
    with closing(db()) as conn, conn:
        cur = conn.execute("INSERT INTO records(payload) VALUES (?)", (record.model_dump_json(),))
        return {"id":cur.lastrowid, **payload}

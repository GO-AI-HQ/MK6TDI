"""Execute actual OpenVAG API routes against a disposable empty schema."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile

with tempfile.TemporaryDirectory(prefix="openvag-acceptance-") as tmp:
    database = Path(tmp) / "empty.db"
    with sqlite3.connect(database) as connection:
        connection.executescript((Path(__file__).resolve().parent.parent / "OpenVAG/db/schema.sql").read_text())
    os.environ["DATABASE_URL"] = str(database)
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as client:
        health = client.get("/health")
        stats = client.get("/api/v1/stats")
        missing = client.get("/api/v1/dtc/P2002")
        assert health.status_code == 200 and health.json()["database"] == "connected"
        assert stats.status_code == 200 and all(v == 0 for v in stats.json().values())
        assert missing.status_code == 404
    print(json.dumps({"checks":["upstream health route", "five empty schema counts", "missing DTC returns 404"],
                      "corpus_present":False, "counts":stats.json()}))

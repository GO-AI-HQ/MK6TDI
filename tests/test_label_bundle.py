import json
from fastapi.testclient import TestClient
from mechanic import label_bundle
from mechanic.api import app


def test_label_bundle_preserves_raw_numbered_channel_uncertainty():
    data = label_bundle.bundle()
    assert data["description_count"] == 64
    assert not any(p["controller_identity_matches"] for p in data["packs"])
    for pack in data["packs"]:
        assert pack["verified_numbered_mapping_count"] == 0
        for field in pack["descriptions"]:
            assert field["raw_decoder"] is None
            assert not field["numbered_channel_mapping_verified"]
            assert not any(alias.startswith("Channel ") for alias in field["export_header_aliases"])
    assert "vin" not in json.dumps(data).lower()


def test_label_binding_requires_confirmed_exact_versions():
    controllers = {t["module"]: {**t, "confidence": "confirmed"} for t in label_bundle.TARGETS.values()}
    matched = label_bundle.bundle(controllers)
    assert all(p["controller_identity_matches"] for p in matched["packs"])
    controllers["02"]["software_version"] = "different"
    mismatched = label_bundle.bundle(controllers)
    assert not next(p for p in mismatched["packs"] if p["id"] == "dq250")["controller_identity_matches"]
    assert matched["revision"] == mismatched["revision"]
    controllers["01"]["confidence"] = "provisional"
    assert not any(p["controller_identity_matches"] for p in label_bundle.bundle(controllers)["packs"])


def test_label_download_auth_and_profiles_compatibility(monkeypatch, tmp_path):
    monkeypatch.setenv("MECHANIC_PASSWORD", "synthetic-test-password")
    monkeypatch.setenv("MECHANIC_READ_TOKEN", "synthetic-label-reader-" * 3)
    monkeypatch.setenv("MECHANIC_DB", str(tmp_path / "synthetic.sqlite"))
    monkeypatch.delenv("MECHANIC_BUCKET", raising=False)
    client = TestClient(app)
    assert client.get("/api/labels/bundle").status_code == 401
    response = client.get("/api/labels/bundle", auth=("mechanic", "synthetic-test-password"))
    assert response.status_code == 200
    assert "mechanic-controller-labels.json" in response.headers["Content-Disposition"]
    assert response.headers["cache-control"] == "no-store"
    profiles = client.get("/api/profiles", headers={"X-Mechanic-Read-Token": "synthetic-label-reader-" * 3}).json()
    assert set(profiles) == {"cjaa", "dq250"}
    assert profiles["cjaa"]["label_bundle"]["description_count"] == 64
    assert profiles["dq250"]["controller_target"] is None
    assert client.get("/api/records", auth=("mechanic", "synthetic-test-password")).json() == []

"""Catalog interaction checks using synthetic offers; never contacts a supplier."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mechanic import procurement as catalog, vehicle

BASE = "http://127.0.0.1:18080"
NOW = datetime.now(timezone.utc)
profile = vehicle.VehicleProfile(engine_code="CJAA", transmission="DQ250")
rows = [{"id": 1, "date": NOW.date().isoformat(), "kind": "vehicle", "confidence": "confirmed", "notes": "{}", "vehicle_profile": profile.model_dump()}]
diagnostic = {"components": [], "controller_identities": {}}
v = vehicle.identity(rows, diagnostic)
offers = []
for index, source in enumerate(catalog.SOURCES[:5]):
    offer = catalog.base_offer(source)
    if index == 0:
        offer.update(item_price_cents=44998, currency="USD", price_status="live supplier offer", availability="in stock", retrieved_at=NOW.isoformat())
    else:
        offer.update(price_status="supplier unavailable; check seller", retrieved_at=NOW.isoformat())
    offers.append(offer)
snapshot = {"schema_version": 1, "family": "dmf", "retrieved_at": NOW.isoformat(), "offers": offers}
rows.append({"id": 2, "kind": "catalog", "notes": json.dumps(snapshot), "confidence": "confirmed"})
data = catalog.catalog(rows, v, diagnostic, now=NOW)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("MECHANIC_CHROMIUM") or None)
    page = browser.new_page(http_credentials={"username": "mechanic", "password": "synthetic-test-password"}, viewport={"width": 1440, "height": 1050})
    errors, refreshes = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    def respond(route):
        if route.request.method == "POST":
            payload = route.request.post_data_json
            assert payload == {"family": "dmf"}
            refreshes.append(payload)
        route.fulfill(content_type="application/json", body=json.dumps(data))
    page.route("**/api/procurement**", respond)
    page.goto(BASE)
    expect(page.locator("#catalogoffers .offer-card")).to_have_count(5)
    expect(page.locator(".offer-card.recommended .offer-price")).to_have_text("$449.98")
    expect(page.locator("#catalogoffers")).to_contain_text("No economy option")
    expect(page.locator("#valuechoice")).to_contain_text("Only one reviewed")
    assert not page.locator("#evidenceworkspace").evaluate("el=>el.open")
    page.locator("#refreshprices").click()
    expect(page.locator("#catalogmessage")).to_contain_text("Supplier check completed")
    assert refreshes == [{"family": "dmf"}]
    page.locator("#stockonly").check()
    expect(page.locator("#catalogoffers .offer-card")).to_have_count(1)
    page.locator("#stockonly").uncheck()
    page.locator(".offer-card").first.locator("summary").click()
    expect(page.locator(".offer-card").first.locator(".fitment-form button")).to_be_disabled()
    page.locator(".offer-card").first.locator("summary").click()
    if os.getenv("MECHANIC_SCREENSHOT_DIR"):
        path = Path(os.environ["MECHANIC_SCREENSHOT_DIR"])
        path.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path / "catalog-desktop.png"), full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile layout overflows"
    if os.getenv("MECHANIC_SCREENSHOT_DIR"):
        page.screenshot(path=str(path / "catalog-mobile.png"), full_page=True)
    assert not errors, errors
    browser.close()

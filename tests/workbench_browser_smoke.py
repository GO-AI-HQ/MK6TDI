"""Complete-cost and service flows using synthetic private data and no supplier calls."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mechanic import procurement, costing, maintenance, vehicle
from mechanic.clock import local_date

NOW, TODAY = datetime.now(timezone.utc), local_date()
rows = [{"id": 1, "date": TODAY.isoformat(), "kind": "vehicle", "confidence": "confirmed", "notes": "{}",
         "vehicle_profile": vehicle.VehicleProfile(vin="3VWLL7AJ0DM000001", engine_code="CJAA", transmission="DQ250",
             pricing_zip="12345", goal_start_mileage=242000).model_dump()}]
diagnostic = {"components": [], "controller_identities": {}}
v = vehicle.identity(rows, diagnostic)
v["current_mileage"] = 242000
offers = []
for source in procurement.SOURCES:
    if source["family"] != "dmf":
        continue
    offer = procurement.base_offer(source)
    if source["id"] in ("cascade-luk", "teamvehicle-luk"):
        offer.update(item_price_cents=40000 if source["id"] == "cascade-luk" else 30000,
                     currency="USD", price_status="live supplier offer", availability="in stock", retrieved_at=NOW.isoformat())
    offers.append(offer)
snapshot = {"schema_version": 1, "family": "dmf", "retrieved_at": NOW.isoformat(), "offers": offers}
rows.append({"id": 2, "kind": "catalog", "confidence": "confirmed", "notes": json.dumps(snapshot)})
for ident, source_id, shipping in [(3, "cascade-luk", 1000), (4, "teamvehicle-luk", None)]:
    payload = costing.CostQuoteInput(source_id=source_id, destination_zip="12345", observed_on=TODAY,
        reference="Synthetic checkout observation", unit_price_cents=40000 if ident == 3 else 30000,
        shipping_cents=shipping, tax_cents=3000, core_deposit_cents=0, fees_cents=0, zero_costs_confirmed=True)
    quote = costing.freeze(payload, next(o for o in offers if o["source_id"] == source_id), v)
    rows.append({"id": ident, "kind": "costquote", "confidence": "confirmed", "cost_quote": quote.model_dump(mode="json")})
event = maintenance.ServiceEvent(item="dsg_service", completed_on=TODAY-timedelta(days=100), mileage=200000,
    reference="Synthetic old service invoice", evidence_quality="documented", vehicle_key=v["vehicle_key"])
rows.append({"id": 5, "date": event.completed_on.isoformat(), "kind": "maintenance", "title": "DSG service", "confidence": "confirmed", "service_event": event.model_dump(mode="json")})
rows.append({"id": 6, "date": TODAY.isoformat(), "kind": "maintenance", "title": "Synthetic reported timing belt work", "confidence": "provisional", "notes": "Replacement reported; actual completion date and mileage unknown."})
counter = 10


def response_data():
    data = procurement.catalog(rows, v, diagnostic, now=NOW)
    data["cost_comparison"] = costing.compare(rows, v, "dmf", TODAY)
    data["care_plan"] = maintenance.roadmap(rows, v, diagnostic, TODAY)
    return data


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("MECHANIC_CHROMIUM") or None)
    page = browser.new_page(http_credentials={"username": "mechanic", "password": "synthetic-test-password"},
                            viewport={"width": 1440, "height": 1050}, timezone_id="America/New_York")
    errors, submitted = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    def route_catalog(route):
        global counter
        if route.request.url.endswith("/quotes") and route.request.method == "POST":
            payload = route.request.post_data_json
            submitted.append(payload)
            assert payload["unit_price_cents"] is None and payload["shipping_cents"] is None
            quote = costing.freeze(costing.CostQuoteInput(**payload), next(o for o in offers if o["source_id"] == payload["source_id"]), v)
            counter += 1
            rows.append({"id": counter, "kind": "costquote", "confidence": "confirmed", "cost_quote": quote.model_dump(mode="json")})
        route.fulfill(content_type="application/json", body=json.dumps(response_data()))
    def route_service(route):
        global counter
        payload = maintenance.ServiceInput(**route.request.post_data_json)
        event = maintenance.ServiceEvent(**payload.model_dump(), vehicle_key=v["vehicle_key"])
        counter += 1
        rows.append({"id": counter, "date": payload.completed_on.isoformat(), "kind": "maintenance", "title": "Synthetic DSG service", "confidence": "confirmed", "service_event": event.model_dump(mode="json")})
        route.fulfill(content_type="application/json", body=json.dumps(maintenance.roadmap(rows, v, diagnostic, TODAY)))
    page.route("**/api/procurement**", route_catalog)
    page.route("**/api/maintenance/services", route_service)
    page.goto("http://127.0.0.1:18080")
    expect(page.locator("#costcomparisons")).to_contain_text("$440.00")
    expect(page.locator("#costcomparisons")).to_contain_text("Missing: Shipping")
    expect(page.locator("#caregoal")).to_contain_text("492,000")
    expect(page.locator("#carebuckets")).to_contain_text("due for review")
    expect(page.locator("#carelegacy")).to_contain_text("1 existing service statement needs")
    page.locator("#carelegacy summary").click()
    expect(page.locator("#carelegacy")).to_contain_text("Synthetic reported timing belt work")
    expect(page.locator("#carelegacy")).to_contain_text("completion date and mileage unknown")
    page.locator("#carelegacy summary").click()
    page.locator('[data-source-id="cascade-luk"] .secondary-button').click()
    expect(page.locator('#costquote [name="unit_price_cents"]')).to_have_value("400.00")
    page.locator('#costquote [name="unit_price_cents"]').fill("")
    page.locator('#costquote [name="reference"]').fill("Synthetic incomplete checkout")
    page.locator("#costquote button").click()
    expect(page.locator("#costmessage")).to_contain_text("Quote saved")
    assert submitted and submitted[0]["destination_zip"] == "12345"
    expect(page.locator("#costcomparisons")).to_contain_text("No quote amounts recorded")
    page.locator("#serviceentry > summary").click()
    page.locator('#servicehistory [name="item"]').select_option("dsg_service")
    page.locator('#servicehistory [name="mileage"]').fill("240000")
    page.locator('#servicehistory [name="evidence_quality"]').select_option("documented")
    page.locator('#servicehistory [name="reference"]').fill("Synthetic current service invoice")
    page.locator("#servicehistory button").click()
    expect(page.locator("#servicemessage")).to_contain_text("Service history saved")
    expect(page.locator("#carebuckets")).to_contain_text("280,000")
    expect(page.locator("#caregoal")).to_contain_text("492,000")
    with page.expect_download() as download_info:
        page.locator("#decisionbrief").click()
    assert download_info.value.suggested_filename == "mechanic-decision-brief.txt"
    page.locator("#evidenceworkspace > summary").click()
    expect(page.locator("#labelbundlestatus")).to_contain_text("47 descriptions")
    expect(page.locator("#labelbundlestatus")).to_contain_text("17 descriptions")
    with page.expect_download() as bundle_download:
        page.locator("#labeldownload").click()
    assert bundle_download.value.suggested_filename == "mechanic-controller-labels.json"
    page.locator("#evidenceworkspace > summary").click()
    page.locator("#costentry > summary").click()
    page.locator("#serviceentry > summary").click()
    if os.getenv("MECHANIC_SCREENSHOT_DIR"):
        path = Path(os.environ["MECHANIC_SCREENSHOT_DIR"])
        path.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path / "workbench-desktop.png"), full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Mobile layout overflows"
    assert page.locator("#costcomparisons .table-wrap").first.evaluate("el=>el.scrollWidth<=el.clientWidth"), "Mobile quote total requires sideways scrolling"
    cash = page.locator('#costcomparisons td[data-label="Cash due"]').first.bounding_box()
    assert cash and cash["x"] >= 0 and cash["x"] + cash["width"] <= 390, "Cash total is offscreen"
    if os.getenv("MECHANIC_SCREENSHOT_DIR"):
        page.screenshot(path=str(path / "workbench-mobile.png"), full_page=True)
    assert not errors, errors
    browser.close()

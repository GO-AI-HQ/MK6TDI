"""The consumer workflow, using synthetic reports and no supplier or car connection."""
import json
import os
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mechanic.shop_brief import build
from mechanic.vehicle import identity,VehicleProfile
from mechanic.clock import local_date
from mechanic.diagnostics import correlate

rows=[{"id":1,"kind":"vehicle","date":str(local_date()),"title":"Synthetic car","confidence":"confirmed","notes":"{}",
       "vehicle_profile":VehicleProfile(vin="WVWZZZ1KZDW000001",engine_code="CJAA",transmission="DQ250").model_dump()},
      {"id":2,"kind":"fault","date":str(local_date()),"title":"Synthetic code","confidence":"provisional","notes":"","code":"P2002"}]
diagnostic=correlate(rows)
brief=build(rows,identity(rows,diagnostic),diagnostic)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("MECHANIC_CHROMIUM") or None)
    page=browser.new_page(http_credentials={"username":"mechanic","password":"synthetic-test-password"})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.route("**/api/repair/brief",lambda route:route.fulfill(json=brief))
    def imported(route):
        data=route.request.post_data_json
        assert data["source"]=="OBDeleven" and "P200200" in data["text"]
        brief["scan"].update(status="Imported report; fault status unverified",source="OBDeleven",captured_on=data["captured_on"],codes=[{"code":"P2002","reported_forms":["P200200"],"status":"not verified"}])
        route.fulfill(json={"duplicate":False,"notice":"Synthetic report saved."})
    page.route("**/api/scans",imported)
    page.goto("http://127.0.0.1:18080")
    expect(page.locator("#shopdecision h2")).to_have_text("Take a clear request to your mechanic.")
    expect(page.locator("#shopbrief")).to_contain_text("Fresh scan report needed")
    page.get_by_text("Add your latest full scan",exact=True).click()
    page.locator("#scanreport textarea").fill("Synthetic full scan report\nP200200")
    page.get_by_role("button",name="Import scan & update request").click()
    expect(page.locator("#shopbrief")).to_contain_text("Reported codes: P200200")
    with page.expect_download() as download:
        page.locator("#shoptext").click()
    assert download.value.suggested_filename=="mechanic-workshop-request.txt"
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    assert not errors,errors
    browser.close()

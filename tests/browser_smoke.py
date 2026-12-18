"""Browser acceptance against the disposable CI container; synthetic records only."""
import httpx
import os
from playwright.sync_api import sync_playwright, expect

BASE="http://127.0.0.1:18080"
AUTH=("mechanic","synthetic-test-password")
with httpx.Client(base_url=BASE,auth=AUTH,timeout=10) as client:
    for title,values in [("Synthetic rail A",[300,320,310]),("Synthetic rail B",[400,420,410])]:
        raw="time;Fuel pressure control: High fuel pressure (actual);Fuel pressure control: High fuel pressure (specified)\n"
        raw+="\n".join(f"{i*500};{v};{v+10}" for i,v in enumerate(values))+"\n"
        response=client.post("/api/charts",json={"date":"2026-01-01","title":title,"condition":"Synthetic CI","csv":raw})
        response.raise_for_status()

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("MECHANIC_CHROMIUM") or None)
    page=browser.new_page(http_credentials={"username":AUTH[0],"password":AUTH[1]})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(BASE)
    expect(page.locator("#partscatalog h2")).to_be_visible()
    expect(page.locator("#evidenceworkspace")).not_to_have_attribute("open", "")
    page.locator("#openevidence").click()
    expect(page.locator("#chartlist button")).to_have_count(2)
    expect(page.locator("#chartplot svg").first).to_be_visible()
    expect(page.locator("#chartplot svg path").first).to_have_attribute("d",__import__("re").compile(r"^M.+L"))
    expect(page.locator("#chartlist button[aria-pressed=true]")).to_have_count(1)
    page.locator("#chartlist button[aria-pressed=false]").click()
    expect(page.locator("#chartplot svg").first).to_be_visible()
    expect(page.locator("#chartlist button[aria-pressed=true]")).to_have_count(1)
    expect(page.locator("#chartplot input[type=range]")).to_be_visible()
    assert page.locator("#chartplot").evaluate("(el)=>Boolean(el.compareDocumentPosition(document.getElementById('chartsummary')) & Node.DOCUMENT_POSITION_FOLLOWING)")
    assert not errors,errors
    browser.close()

"""Exercise the real plaintext worker through the repository UI."""
import os
from playwright.sync_api import sync_playwright,expect

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("MECHANIC_CHROMIUM") or None)
    page=browser.new_page(http_credentials={"username":"mechanic","password":"synthetic-test-password"})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto("http://127.0.0.1:18080")
    page.locator("#openevidence").click()
    row=page.locator("#repositories article").filter(has=page.get_by_role("link",name="PyVCDS",exact=True))
    row.get_by_text("Open offline tool",exact=True).click()
    row.get_by_role("button",name="Run offline preview").click()
    expect(row.locator("pre")).to_contain_text('"group": 10')
    expect(row.locator("pre")).to_contain_text('"controller_mapping_verified": false')
    expect(row.get_by_text("Offline preview only.",exact=False)).to_be_visible()
    row.locator("textarea").fill('{"text":"REDIRECT,../outside.lbl,ANY"}')
    row.get_by_role("button",name="Run offline preview").click()
    expect(row.get_by_text("Offline input could not be decoded.",exact=False)).to_be_visible()
    assert not errors,errors
    browser.close()

"""Desktop/mobile tests against synthetic data, not a live Home Assistant."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1] / "control_center"
def route(request):
    name = request.request.url.split("http://cc.test/",1)[-1]
    if name == "api/overview":
        request.fulfill(json={"version":"0.2.0-beta.6","modules":[
            {"key":"storage","label":"Storage & SMART","status":"not_connected"},
            {"key":"network","label":"Network & devices","status":"unavailable"}]})
    elif name in ("","app.js","style.css"):
        request.fulfill(path=ROOT/(name or "index.html"))
    else:
        request.abort()
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (360,1280):
        page=browser.new_page(viewport={"width":width,"height":800})
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.route("http://cc.test/**",route)
        page.goto("http://cc.test/")
        page.locator("#module-storage").get_by_text("not connected",exact=True).wait_for()
        assert page.locator("#module-network").get_by_text("unavailable",exact=True).is_visible()
        assert page.locator("#version").inner_text()=="0.2.0-beta.6"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
        page.close()
    browser.close()

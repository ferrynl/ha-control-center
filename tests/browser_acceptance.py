"""Desktop/mobile tests against synthetic data, not a live Home Assistant."""
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1] / "control_center"
def route(request):
    name = request.request.url.split("http://cc.test/",1)[-1]
    if name == "api/overview":
        request.fulfill(json={"version":"0.2.0-beta.8","modules":[
            {"key":"storage","label":"Storage & SMART","status":"partial"},
            {"key":"backups","label":"Backups","status":"reported"},
            {"key":"network","label":"Network & devices","status":"unavailable"},
            {"key":"bandwidth","label":"Traffic & bandwidth","status":"partial"},
            {"key":"performance","label":"Performance","status":"not_connected"}, {"key":"health","label":"Health center","status":"partial"}, {"key":"incidents","label":"Logs & incidents","status":"partial"}]})
    elif name == "api/network/dns":
        request.fulfill(json={"status":"reported","results":[{"method":"doh","sent":6,"received":5,"avg_ms":12,"jitter_ms":2}]})
    elif name in ("api/network/router","api/network/zyxel"):
        request.fulfill(json={"status":"unavailable"})
    elif name == "api/network/health-history":
        request.fulfill(json={"status": "reported", "samples": [
            {"source": "NextDNS", "checked_at": "2026-12-13T08:03:00+00:00",
             "results": [{"method": "doh", "avg_ms": 12, "jitter_ms": 2}]}
        ]})
    elif name == "api/incidents":
        request.fulfill(json={"entries":[{"source":"NextDNS","status":"reported","checked_at":None},{"source":"OpenWrt","status":"unavailable","checked_at":None}]})
    elif name == "api/imported-history":
        request.fulfill(json={"status": "reported",
            "bandwidth": [{"hour": "2026-10-25T02", "kind": "host", "source": "eth0",
                           "label": "Host", "rx": 0, "tx": 128}],
            "performance": [{"sampled_at": 1797148800, "cpu": 0, "ram": None, "swap": 3}]})
    elif name == "api/bandwidth/source":
        request.fulfill(json={"path": "/api/hassio_ingress/abc123abc123abc123"})
    elif name.startswith(("api/bandwidth/report?", "api/hassio_ingress/abc123abc123abc123/api/traffic?")):
        query = parse_qs(urlsplit(request.request.url).query)
        selected = query["date"][0]
        bucket = selected + "T02" if query["period"][0] == "day" else selected
        request.fulfill(json={"status": "reported", "start": selected, "end": selected,
            "first": selected + "T00", "rows": [{"source": "eth0", "label": "Host", "rx": 0, "tx": 128}],
            "buckets": [{"bucket": bucket, "rx": 0, "tx": 128}],
            "destinations_status": "reported", "destinations": [
                {"ip": "192.0.2.1", "domain": "example.test", "protocol": "TCP", "port": 443,
                 "scope": "Lokaal / speciaal IP", "rx": 0, "tx": 128}
            ]})
    elif name == "api/bandwidth":
        request.fulfill(json={"status": "partial", "checked_at": "2026-12-13T08:03:00+00:00",
            "traffic": [{"label": "OpenWrt WAN", "rx": 0, "tx": None,
                         "rx_sampled_at": "2026-12-13T08:01:00+00:00", "tx_sampled_at": None}]})
    elif name == "api/backups":
        request.fulfill(json={"status": "reported", "checked_at": "2026-12-13T08:03:00+00:00",
            "backups": [{"date": "2026-12-12T08:00:00+00:00", "type": "full", "size_mb": 14136.2}]})
    elif name == "api/storage/smart":
        request.fulfill(json={"reason": "permission_denied", "worker_alive": True,
                             "binary_available": True, "device_count": 1, "sampled_at": 1797148800,
                             "failed_devices": 1, "devices": []})
    elif name == "api/storage":
        request.fulfill(json={"status": "partial", "history_status": "available",
            "checked_at": "2026-12-13T08:03:00+00:00", "apps": [
                {"slug": "one", "name": "First app", "coverage": "partial",
                 "data_bytes": 2048, "config_bytes": None, "reported_bytes": 2048},
                {"slug": "two", "name": "Second app", "coverage": "unavailable",
                 "data_bytes": None, "config_bytes": None, "reported_bytes": None}]})
    elif name == "api/storage/history/one":
        request.fulfill(json={"daily": [
            {"day": "2026-12-13", "coverage": "partial", "data_bytes": 2048,
             "config_bytes": None, "reported_bytes": 2048}]})
    elif name == "api/storage/history/two":
        request.fulfill(json={"daily": []})
    elif name in ("","app.js","style.css"):
        request.fulfill(path=ROOT/(name or "index.html"))
    else:
        request.abort()
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (360, 768, 1280, 1920):
        page=browser.new_page(viewport={"width":width,"height":800})
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.route("http://cc.test/**",route)
        page.goto("http://cc.test/")
        page.get_by_role("heading", name="Dashboard").wait_for()
        page.locator(".dashboard-card").first.wait_for()
        assert page.locator(".dashboard-card").count()==7
        assert page.locator("#modules section").count()==0
        def navigate(key):
            if width <= 760:
                page.locator("#menu-toggle").click()
            page.locator(f'#navigation a[href="#{key}"]').click()
            page.locator(f"#module-{key}").wait_for()
            assert page.locator("#modules section").count()==1
            assert page.locator(f'#navigation a[href="#{key}"]').get_attribute("aria-current")=="page"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        navigate("storage")
        storage = page.locator("#module-storage")
        storage.get_by_role("button", name="Check collector status").click()
        storage.get_by_text("The collector could not access a disk or its snapshot.").wait_for()
        storage.get_by_role("img", name="Daily reported storage", exact=False).wait_for()
        storage.get_by_role("img", name="App storage comparison").wait_for()
        storage.get_by_role("button", name="Enlarge chart").first.click()
        page.get_by_role("dialog").wait_for()
        page.get_by_role("button", name="Close", exact=True).click()
        assert storage.get_by_role("row", name="First app", exact=False).get_by_text("≥ 2 KiB").is_visible()
        app_header = storage.get_by_role("columnheader", name="App", exact=True)
        app_header.get_by_role("button").click()
        app_header.get_by_role("button").click()
        assert app_header.get_attribute("aria-sort") == "descending"
        assert storage.get_by_role("row").nth(1).get_by_role("button", name="Second app").is_visible()
        storage.get_by_role("button", name="Second app").click()
        storage.get_by_text("No daily measurements yet.").wait_for()
        storage.get_by_role("button", name="First app").click()
        storage.get_by_text("Show daily measurements").click()
        assert storage.get_by_role("cell", name="2026-12-13", exact=True).is_visible()
        navigate("bandwidth")
        bandwidth = page.locator("#module-bandwidth")
        bandwidth.get_by_role("img", name="Verkeer over tijd").wait_for()
        assert bandwidth.get_by_role("status").get_by_text("Live HA Bandwidth", exact=False).is_visible()
        assert bandwidth.get_by_role("row", name="OpenWrt WAN", exact=False).get_by_text("0 B", exact=True).is_visible()
        assert bandwidth.get_by_role("cell", name="example.test", exact=True).is_visible()
        filter_box = bandwidth.get_by_role("searchbox", name="Bestemmingen filteren")
        filter_box.fill("afwezig")
        assert bandwidth.get_by_text("Geen overeenkomende metingen.").is_visible()
        filter_box.fill("")
        assert bandwidth.get_by_role("cell", name="192.0.2.1", exact=True).is_visible()
        with page.expect_download() as download:
            bandwidth.get_by_role("button", name="Exporteren als CSV").click()
        assert download.value.path().read_text().splitlines()[-1] == f"{date.today()}T02,0,128"
        bandwidth.get_by_label("Gegevensbron").select_option("import")
        bandwidth.get_by_role("status").get_by_text("Geïmporteerde historie", exact=False).wait_for()
        bandwidth.get_by_role("button", name="Week", exact=True).click()
        bandwidth.get_by_role("button", name="Week", exact=True).and_(bandwidth.locator("[aria-pressed=true]")).wait_for()
        bandwidth.get_by_role("img", name="Verkeer over tijd").wait_for()
        navigate("performance")
        page.locator("#module-performance").get_by_role("cell", name="0%", exact=True).wait_for()
        page.locator("#module-performance").get_by_role("img", name="Imported performance history").wait_for()
        navigate("backups")
        backups = page.locator("#module-backups")
        backups.get_by_role("columnheader", name="Whole backup size").wait_for()
        backups.get_by_role("img", name="Backup size history").wait_for()
        assert backups.get_by_text("full", exact=True).is_visible()
        assert storage.count() == 0
        navigate("network")
        assert page.locator("#module-network").get_by_text("unavailable",exact=True).is_visible()
        navigate("health")
        page.get_by_role("img",name="DNS unanswered queries").wait_for()
        page.get_by_role("img",name="NextDNS HTTPS history").wait_for()
        navigate("incidents")
        page.get_by_role("cell",name="OpenWrt").wait_for()
        page.get_by_label("Filter diagnostic status").select_option("attention")
        assert page.get_by_role("cell",name="NextDNS").count()==0
        assert page.locator("#version").inner_text()=="0.2.0-beta.8"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
        page.close()
    browser.close()

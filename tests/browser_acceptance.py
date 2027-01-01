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
            {"key":"security","label":"Security checks","status":"partial"},
            {"key":"migration","label":"Settings · Migration","status":"partial"},
            {"key":"backups","label":"Backups","status":"reported"},
            {"key":"network","label":"Network & devices","status":"unavailable"},
            {"key":"bandwidth","label":"Traffic & bandwidth","status":"partial"},
            {"key":"performance","label":"Performance","status":"not_connected"}, {"key":"health","label":"Health center","status":"partial"}, {"key":"incidents","label":"Logs & incidents","status":"partial"}]})
    elif name == "api/network":
        request.fulfill(json={"scope": "Network sensors", "traffic": [
            {"period": "day", "source": "openwrt", "rx": 1024, "tx": 128}],
                              "preferences": {"budget": {"source": "host", "warn_percent": 80,
                                                        "reset_day": 1, "scope": "Preference"},
                                              "pending_preferences": []}})
    elif name == "api/network/dns/settings":
        if request.request.method == "POST":
            data = request.request.post_data_json
            assert data == {"test_ipv6": False, "ipv4_primary": "", "ipv4_secondary": ""}
            request.fulfill(json={"configured": True, "test_ipv6": False})
        else:
            request.fulfill(json={"configured": True, "test_ipv6": True})
    elif name in ("api/network/router/settings", "api/network/modem/settings"):
        if request.request.method == "POST":
            assert request.request.headers["x-cc-network"] == "save"
            data = request.request.post_data_json
            assert data == {"mode": "sensors", "download": "sensor.modem_rx", "upload": "sensor.modem_tx"}
            request.fulfill(json=data)
        else:
            request.fulfill(json={"mode": "environment"})
    elif name == "api/security":
        request.fulfill(status=503, body="Unavailable")
    elif name == "api/security/source-check":
        request.fulfill(json={"scanned": 4, "rules": 4, "errors": [], "findings": [{
            "file": "control_center/example.py", "line": 7, "rule": "dynamic-sql", "message": "Review SQL.",
        }]})
    elif name == "api/security/scan":
        page = request.request.frame.page
        if request.request.method == "POST":
            action = request.request.headers["x-cc-scan"]
            if action == "clear":
                request.fulfill(json={"state": "cleared", "managed_controls": True, "finished_at": 1797148801})
                return
            assert action == "select"
            assert request.request.post_data_json == ["23e0b5b5_example_app"]
            page.scan_requested = True
            request.fulfill(status=202, json={"state": "running", "accepted": True, "managed_controls": True,
                "progress": {"phase": "scan", "visited": ["discovery", "database", "scan"],
                             "images_total": 1, "images_done": 0, "apps_total": 2, "apps_done": 0,
                             "active_app": "example_app"}})
        elif getattr(page, "scan_requested", False):
            request.fulfill(json={"state": "completed", "managed_controls": True, "finished_at": 1797148800, "started_at": 1797148799, "scanned": 2, "failed": 0,
                "snapshot_at": 1797148800,
                "events": [{"phase": "scan", "event": "app_start", "slug": "example_app", "at": 1797148799},
                           {"phase": "scan", "event": "app_end", "slug": "example_app", "at": 1797148799.2, "packages": 36}],
                "progress": {"phase": "publishing", "visited": ["discovery", "database", "scan", "inventory", "publishing"],
                             "images_total": 1, "images_done": 1, "apps_total": 2, "apps_done": 2,
                             "apps": [{"slug": "example_app", "state": "completed", "cached": False},
                                      {"slug": "other_app", "state": "completed", "cached": True}]}})
        else:
            request.fulfill(json={"state": "idle", "managed_controls": True})
    elif name.startswith(("api/security/findings?", "api/security/findings.csv?")):
        query = parse_qs(urlsplit(request.request.url).query)
        rows = [
            {"id": "CVE-2026-1234", "title": "TLS validation", "app": "example_app", "package": "openssl",
             "installed": "1.0", "fixed": "1.1", "severity": "high", "file": "requirements.txt", "line": "12", "target": "Python", "package_id": "openssl@1.0"},
            {"id": "GHSA-example", "title": "Package issue", "app": "other_app", "package": "other",
             "installed": "2.0", "fixed": "", "severity": "low"},
            {"id": "CVE-2026-3456", "title": "Third package", "app": "third_app", "package": "curl",
             "installed": "3.0", "fixed": "3.1", "severity": "medium"},
        ]
        terms = query.get("q", [""])[0].casefold().split()
        rows = [row for row in rows
                if all(term in " ".join(row.values()).casefold() for term in terms)
                and query.get("severity", [row["severity"]])[0] == row["severity"]
                and row["app"] in query.get("app", [row["app"]])
                and (query.get("fix") != ["available"] or row["fixed"])]
        if name.startswith("api/security/findings.csv?"):
            assert query["app"] == ["example_app", "other_app"] and "page" not in query
            request.fulfill(content_type="text/csv", body="App;Advies-ID\r\n" +
                            "".join(f"{row['app']};{row['id']}\r\n" for row in rows))
            return
        request.fulfill(json={"status": "partial", "sampled_at": 1797148800, "page_size": 50,
                             "total": len(rows), "findings": rows,
                             "apps_with_details": ["example_app", "other_app", "third_app"],
                             "coverage": [{"slug": slug, "status": "findings", "identity": "matched",
                                           "counts": {"high": 1}, "details_available": True}
                                          for slug in ("example_app", "other_app", "third_app")]})
    elif name == "api/security/cves":
        request.fulfill(json={"status": "reported", "sampled_at": 1797148800, "worker_version": "0.2.0-beta.27", "apps": [{"slug":"23e0b5b5_example_app", "running_identity":"matched", "status":"findings", "counts":{"high": 2}}]})
    elif name == "api/migration":
        request.fulfill(json={"scope": "Read-only source discovery", "sources": [
            {"source": "bandwidth", "status": "detected", "version": "0.30.6"}],
            "imports": {"bandwidth": {"active": True}}, "local_sources": {}})
    elif name == "api/migration/sources":
        request.fulfill(json={"addons": []})
    elif name == "api/migration/settings":
        request.fulfill(json={"status": "unavailable"})
    elif name == "api/network/dns":
        request.fulfill(json={"status":"reported","results":[{"method":"doh","sent":6,"received":5,"avg_ms":12,"jitter_ms":2}]})
    elif name == "api/network/zyxel":
        request.fulfill(json={"status":"partial","interfaces":[{"name":"Home Assistant WAN-sensoren","rx":1024,"tx":None}],
                              "sensor_errors":{"tx":"Sensor bestaat niet in Home Assistant."}})
    elif name == "api/network/router":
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
            "performance": [{"sampled_at": 1797148800, "cpu": 0, "ram": None, "swap": 3}],
            "security_observations": [{"sampled_at": 1797148800, "build": {"version": "0.2.0-beta.6"},
                                      "cve": {"status": "matched_build", "total": 3, "fixable": 1}}]})
    elif name == "api/bandwidth/source":
        request.fulfill(json={"path": "/api/hassio_ingress/abc123abc123abc123"})
    elif name.startswith(("api/ipinfo?", "api/hassio_ingress/abc123abc123abc123/api/ipinfo?")):
        assert parse_qs(urlsplit(request.request.url).query)["ip"] == ["8.8.8.8"]
        request.fulfill(json={"asn": "AS15169", "as_name": "Google LLC", "as_domain": "google.com"})
    elif name.startswith(("api/bandwidth/report?", "api/hassio_ingress/abc123abc123abc123/api/traffic?")):
        query = parse_qs(urlsplit(request.request.url).query)
        selected = query["date"][0]
        bucket = selected + "T02" if query["period"][0] == "day" else selected
        if query["kind"] == ["wan"]:
            request.fulfill(json={"status": "reported", "start": selected, "end": selected,
                                  "native_wan": True, "combined": query.get("mode") == ["auto"], "buckets": [{"bucket": bucket, "rx": 1600, "tx": 300}]
                                  if getattr(request.request.frame.page, "native_wan_enabled", False) else []})
            return
        apps = query["kind"] == ["app"]
        devices = query["kind"] == ["device"]
        if query.get("mode") == ["native"]:
            if devices:
                request.fulfill(json={"native_device": True, "collector_active": True, "rows": [
                    {"source": "device_1", "label": "Living room", "rx": 24, "tx": 16},
                    {"source": "device_2", "label": "Office", "rx": 15, "tx": 8},
                ]})
            else:
                request.fulfill(json={})
            return
        app_selected = query.get("source") == ["example_app"]
        next_page = query.get("page") == ["2"]
        destinations = [{"ip": "192.0.2.1", "domain": "example.test", "protocol": "TCP", "port": 443,
                         "scope": "Lokaal / speciaal IP", "rx": 0, "tx": 128}]
        if app_selected:
            destinations = [{"ip": "8.8.8.8", "lookup_ip": "8.8.8.8", "protocol": "UDP", "port": 53,
                             "scope": "Publiek IP", "rx": 2, "tx": 8,
                             "domain": "second.example" if next_page else "first.example"}]
        request.fulfill(json={"status": "reported", "start": selected, "end": selected,
            "combined": query.get("mode") == ["auto"], "first": selected + "T00",
            "last": "2026-12-13T23",
            "router_buckets": [{"bucket": bucket, "rx": 24, "tx": 16}]
                if query["kind"] == ["compare"] and selected == "2026-12-13" else [],
            "rows": ([{"source": "device_1", "label": "Living room", "rx": 32, "tx": 12},
                      {"source": "device_2", "label": "Office", "rx": 0, "tx": 0}] if devices else
                     [{"source": "example_app" if apps else "eth0", "label": "Example app" if apps else "Host",
                       "rx": 0, "tx": 128}]),
            "buckets": [{"bucket": bucket, "rx": 2 if app_selected else 0, "tx": 8 if app_selected else 128}],
            "destinations_status": "reported", "destinations": destinations,
            "destinations_limited": app_selected and not next_page})
    elif name == "api/bandwidth":
        request.fulfill(json={"status": "partial", "checked_at": "2026-12-13T08:03:00+00:00",
            "traffic": [{"label": "OpenWrt WAN", "rx": 0, "tx": None,
                         "rx_sampled_at": "2026-12-13T08:01:00+00:00", "tx_sampled_at": None}]})
    elif name == "api/performance":
        page = request.request.frame.page
        active = page.url.endswith("#performance")
        if active and not getattr(page, "performance_sample_started", False):
            page.performance_sample_started = True
            request.fulfill(json={"status": "unavailable", "checked_at": None})
        else:
            request.fulfill(json={"status": "reported", "checked_at": "2026-12-13T08:03:00+00:00",
                                  "cpu": 12, "ram": {"used_bytes": 2048, "total_bytes": 4096, "percent": 50},
                                  "swap": {"used_bytes": 0, "total_bytes": 0, "percent": None}})
    elif name == "api/performance/history":
        request.fulfill(json={"status": "reported", "samples": [
            {"checked_at": "2026-12-13T08:03:00+00:00", "cpu": 12, "ram": 50, "swap": None}]})
    elif name == "api/backups":
        request.fulfill(json={"status": "reported", "checked_at": "2026-12-13T08:03:00+00:00",
            "backups": [{"date": "2026-12-12T08:00:00+00:00", "type": "full", "size_mb": 14136.2}]})
    elif name == "api/storage/smart":
        request.fulfill(json={"reason": "permission_denied", "worker_alive": True, "sys_rawio": False,
                             "binary_available": True, "device_count": 1, "sampled_at": 1797148800,
                             "failed_devices": 1, "devices": [], "inventory": [{
                                 "device": "sda", "vendor": "ATA", "model": "ShiJi 512GB",
                                 "firmware": "V0414A0", "protocol": "ata", "rotational": False,
                                 "smart_supported": True, "smart_enabled": True,
                                 "read_status": "permission_denied", "read_method": "auto", "exit_status": 2,
                             }]})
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
        page.locator(".dashboard-highlight").first.wait_for()
        assert page.locator(".dashboard-highlight").count()==4
        assert page.locator(".dashboard-card").count()==0
        assert page.get_by_role("heading", name="Migratie", exact=True).count()==0
        assert page.get_by_text("partial", exact=True).count()==0
        assert page.locator("#modules section").count()==0
        dashboard = page.locator(".dashboard-overview")
        dashboard.get_by_role("img", name="Bevindingen per ernst").wait_for()
        dashboard.get_by_role("img", name="NextDNS-latentie").wait_for()
        traffic = page.locator(".dashboard-traffic")
        traffic.get_by_role("img", name="Verkeer over tijd", exact=True).wait_for()
        traffic.get_by_role("button", name="Week", exact=True).click()
        traffic.get_by_role("img", name="Verkeer over tijd", exact=True).wait_for()
        assert traffic.get_by_role("button", name="Week", exact=True).get_attribute("aria-pressed") == "true"
        traffic.get_by_role("button", name="Upload", exact=True).click()
        assert traffic.locator(".traffic-plot.hide-tx").is_visible()
        dashboard.get_by_role("img", name="Grootste appopslag").wait_for()
        dashboard.get_by_text("Volledig ·",exact=False).wait_for()
        security_chart = dashboard.locator(".measurement-chart").filter(has_text="Bevindingen per ernst")
        security_chart.locator("svg [tabindex]").first.dispatch_event("pointerenter")
        assert security_chart.locator(".dashboard-chart-readout").inner_text() == "Kritiek · Bevindingen: 0"
        security_chart.get_by_role("button", name="Grafiek vergroten").click()
        page.get_by_role("dialog").wait_for()
        page.keyboard.press("Escape")
        views=page.get_by_role("group", name="Dashboardweergave")
        views.get_by_role("button", name="Systeem").click()
        assert not traffic.is_visible()
        assert not security_chart.is_visible()
        dashboard.get_by_label("Prestatiemeting").select_option("ram")
        dashboard.get_by_label("Prestatieperiode").select_option("168")
        dashboard.get_by_role("img", name="RAM-historie").wait_for()
        views.get_by_role("button", name="Beheer").click()
        collectors=dashboard.locator(".dashboard-collector-list")
        assert collectors.get_by_role("link", name="OpenWrt").is_visible()
        assert collectors.get_by_role("link", name="NextDNS").count()==0
        dashboard.get_by_label("Meetbronnen filteren").select_option("all")
        assert collectors.get_by_role("link", name="NextDNS").is_visible()
        views.get_by_role("button", name="Alles").click()
        assert traffic.get_by_role("button", name="Week", exact=True).get_attribute("aria-pressed")=="true"
        assert page.locator("#version").is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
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
        storage.get_by_text("Hardware or snapshot access denied. Check the isolated SMART worker permissions.", exact=True).wait_for()
        assert storage.get_by_text("SMART worker CAP_SYS_RAWIO: No", exact=True).is_visible()
        assert storage.get_by_text("Disk reads without metrics: 1", exact=True).is_visible()
        storage.get_by_role("heading", name="Detected disk hardware").wait_for()
        disk = storage.get_by_role("row").filter(has_text="ShiJi 512GB")
        assert disk.get_by_role("cell", name="V0414A0", exact=True).is_visible()
        assert disk.get_by_role("cell", name="Hardware access denied", exact=True).is_visible()
        assert disk.get_by_role("cell", name="Non-rotational", exact=True).is_visible()
        assert storage.get_by_role("heading", name="SMART health measurements").count() == 0
        storage.get_by_role("img", name="Daily reported storage", exact=False).wait_for()
        storage.get_by_role("columnheader", name="App data and configuration growth").wait_for()
        storage.get_by_role("img", name="App storage comparison").wait_for()
        assert storage.get_by_role("cell", name="Beperkte dekking", exact=True).is_visible()
        storage.get_by_role("button", name="Grafiek vergroten").first.click()
        page.get_by_role("dialog").wait_for()
        page.get_by_role("button", name="Close", exact=True).click()
        assert storage.get_by_role("row", name="First app", exact=False).get_by_text("≥ 2 KiB").is_visible()
        app_header = storage.get_by_role("columnheader", name="App", exact=True)
        app_header.get_by_role("button").click()
        app_header.get_by_role("button").click()
        assert app_header.get_attribute("aria-sort") == "descending"
        app_table = app_header.locator("xpath=ancestor::table")
        assert app_table.get_by_role("row").nth(1).get_by_role("button", name="Second app").is_visible()
        storage.get_by_role("button", name="Second app").click()
        storage.get_by_text("No daily measurements yet.").wait_for()
        storage.get_by_role("button", name="First app").click()
        storage.get_by_text("Show daily measurements").click()
        assert storage.get_by_role("cell", name="2026-12-13", exact=True).is_visible()
        navigate("bandwidth")
        bandwidth = page.locator("#module-bandwidth")
        bandwidth.get_by_role("img", name="Verkeer over tijd").wait_for()
        assert bandwidth.get_by_role("status").get_by_text("Server · historie en nieuwe metingen", exact=False).is_visible()
        assert bandwidth.get_by_role("row", name="OpenWrt WAN", exact=False).count() == 0
        assert bandwidth.get_by_role("cell", name="example.test", exact=True).is_visible()
        filter_box = bandwidth.get_by_role("searchbox", name="Bestemmingen filteren")
        filter_box.fill("afwezig")
        assert bandwidth.get_by_text("Geen overeenkomende metingen.").is_visible()
        filter_box.fill("")
        assert bandwidth.get_by_role("cell", name="192.0.2.1", exact=True).is_visible()
        with page.expect_download() as download:
            bandwidth.get_by_role("button", name="Exporteren als CSV").click()
        assert download.value.path().read_text().splitlines()[-1] == f"{date.today()}T02,0,128"
        assert bandwidth.get_by_label("Gegevensbron").count() == 0
        bandwidth.get_by_role("button", name="Apps", exact=True).click()
        bandwidth.get_by_role("button", name="Example app", exact=True).click()
        bandwidth.get_by_role("heading", name="Example app").wait_for()
        bandwidth.get_by_role("button", name="IP-info opvragen voor 8.8.8.8").click()
        bandwidth.get_by_role("cell", name="AS15169 · Google LLC · google.com").wait_for()
        bandwidth.get_by_role("status").get_by_text("Apps · historie en nieuwe metingen", exact=False).wait_for()
        bandwidth.get_by_role("button", name="Meer bestemmingen").click()
        bandwidth.get_by_role("cell", name="second.example").wait_for()
        bandwidth.get_by_role("button", name="Terug naar alle apps").click()
        bandwidth.get_by_role("heading", name="Verkeer per app").wait_for()

        bandwidth.get_by_role("button", name="Week", exact=True).click()
        bandwidth.get_by_role("button", name="Week", exact=True).and_(bandwidth.locator("[aria-pressed=true]")).wait_for()
        bandwidth.get_by_role("img", name="Verkeer over tijd").wait_for()
        page.native_wan_enabled = True
        bandwidth.get_by_role("button", name="OpenWrt WAN", exact=True).click()
        bandwidth.get_by_text("OpenWrt WAN · historie en nieuwe metingen", exact=False).wait_for()
        bandwidth.get_by_role("img", name="Verkeer over tijd").wait_for()
        navigate("performance")
        page.locator("#module-performance").get_by_role("cell", name="0%", exact=True).wait_for()
        performance = page.locator("#module-performance")
        performance.get_by_role("img", name="Imported performance history").wait_for()
        performance.get_by_role("img", name="CPU, RAM and swap utilization over the last hour", exact=False).wait_for()
        performance.get_by_text("Wachten op de eerste lokale meting…").wait_for()
        performance.get_by_text("Geen swap", exact=True).wait_for(timeout=10000)
        navigate("backups")
        backups = page.locator("#module-backups")
        backups.get_by_role("columnheader", name="Whole backup size").wait_for()
        backups.get_by_role("img", name="Backup size history").wait_for()
        backups.get_by_label("Filter backup type").select_option("full")
        assert backups.get_by_role("cell",name="full",exact=True).is_visible()
        assert storage.count() == 0
        navigate("network")
        page.get_by_role("heading", name="OpenWrt-router").wait_for()
        page.get_by_role("img", name="Download en upload per meetbron").wait_for()
        page.get_by_label("Periode WAN-verkeer").select_option("week")
        page.get_by_text("Geen WAN-periodetotalen voor deze datum.").wait_for()
        page.get_by_role("button", name="Laatste importdatum (2026-12-13)").click()
        page.locator("#module-network").get_by_role("cell", name="Geïmporteerde historie", exact=True).wait_for()
        page.get_by_role("cell", name="Living room").wait_for()
        page.get_by_label("Apparaten zoeken").fill("device_2")
        page.get_by_role("cell", name="Office").wait_for()
        assert page.get_by_role("cell", name="Living room").count() == 0
        assert page.locator(".connection-settings").count() == 0
        page.locator("#module-network").get_by_role("link", name="Netwerkinstellingen").click()
        page.get_by_role("checkbox", name="IPv6 testen").uncheck()
        page.get_by_role("button", name="Save NextDNS settings").click()
        page.get_by_text("Opgeslagen. De volgende meting volgt binnen vijf minuten.").wait_for()
        modem = page.locator(".connection-settings").filter(has_text="Modem instellen")
        modem.locator("summary").click()
        modem.get_by_label("Meetbron").select_option("sensors")
        modem.get_by_label("Downloadsensor").fill("sensor.modem_rx")
        modem.get_by_label("Uploadsensor").fill("sensor.modem_tx")
        modem.get_by_role("button", name="Instellingen opslaan").click()
        modem.get_by_text("Opgeslagen. Een nieuwe modemmeting is aangevraagd.").wait_for()
        navigate("security")
        page.get_by_role("heading", name="Central CVE inventory").wait_for()
        page.get_by_text("Procesbeveiliging · niet beschikbaar", exact=True).wait_for()
        security = page.locator("#module-security")
        security.get_by_role("button", name="Broncode controleren").click()
        security.get_by_text("4 bestanden gecontroleerd · 4 regels · 1 signaal voor beoordeling.").wait_for()
        assert security.get_by_role("cell", name="control_center/example.py").is_visible()
        security.get_by_text("Broncodebevindingen · Semgrep", exact=True).click()
        report = security.get_by_label("Semgrep-rapport openen")
        report.set_input_files({"name":"report.csv","mimeType":"text/csv","buffer":
            b'Rule Name,Severity,Line Of Code Url,Status,Rule Description\r\n"example.rule",High,control_center/example.py,Open,"A note,\r\nwith a newline"\r\n'})
        security.get_by_role("cell", name="example.rule", exact=True).wait_for()
        report.set_input_files({"name":"report.json","mimeType":"application/json","buffer":
            b'{"results":[{"check_id":"example.json","path":"example.py","start":{"line":2},"extra":{"severity":"WARNING"}}],"errors":[]}'})
        security.get_by_role("cell", name="example.json", exact=True).wait_for()
        report.set_input_files({"name":"partial.json","mimeType":"application/json","buffer":
            b'{"results":[],"errors":[{"message":"fixture scan error"}]}'})
        security.get_by_text("0 signalen in dit rapport · onvolledige scan (1 scanfout).", exact=True).wait_for()
        report.set_input_files([])
        security.get_by_text("Broncodebevindingen · Semgrep", exact=True).click()
        assert security.get_by_role("heading", name="Imported Security Center observations").count() == 0
        assert security.get_by_role("columnheader", name="Observed at").count() == 0
        assert security.get_by_text("Onvolledig", exact=False).count() == 0
        assert security.get_by_role("link", name="Beveiligingsdiagnostiek downloaden").get_attribute("href") == "api/security/diagnostics.json"
        security.get_by_role("columnheader", name="Detectiebestand", exact=True).wait_for()
        security.get_by_role("cell", name="requirements.txt", exact=True).wait_for()
        security.get_by_text("Bewijs bekijken", exact=True).first.click()
        security.get_by_text("openssl@1.0", exact=True).wait_for()
        security.locator(".finding-evidence[open]").get_by_text("Aangetroffen pakket", exact=True).wait_for()
        security.locator(".finding-evidence[open]").get_by_text("Detectieregel", exact=True).wait_for()
        security.get_by_role("cell", name="12", exact=True).wait_for()
        security.get_by_text("Kies apps voor de scan", exact=True).click()
        security.get_by_role("button", name="Selecteer alle scanbare apps").click()
        assert security.get_by_role("button", name="Scan starten").is_enabled()
        security.get_by_role("button", name="Scanselectie wissen").click()
        assert security.get_by_role("button", name="Scan starten").is_disabled()
        security.get_by_role("group", name="Apps voor de scan").get_by_role("checkbox", name="example_app").check()
        security.get_by_role("button", name="Scan starten").click()
        security.get_by_text("Beveiligingsscan bezig…", exact=True).wait_for()
        security.get_by_text("Images scannen · Bezig", exact=True).wait_for()
        security.get_by_text("Nu scannen: example_app", exact=False).wait_for()
        assert security.get_by_role("button", name="Scan starten").is_disabled()
        security.get_by_text("2 gescand, 0 mislukt.", exact=False).wait_for()
        security.get_by_text("Resultaten verwerken · Klaar", exact=True).wait_for()
        security.get_by_role("cell", name="Image aan Trivy doorgegeven", exact=True).wait_for()
        security.get_by_role("cell", name="Gereed · 36 pakketten", exact=True).wait_for()
        security.get_by_text("Resultaten horen bij deze scan", exact=False).wait_for()
        security.get_by_text("1 / 1 images verwerkt", exact=False).wait_for()
        security.get_by_text("Verwerkte apps (2)", exact=True).click()
        security.get_by_role("cell", name="Scan hergebruikt", exact=True).wait_for()
        security.get_by_role("button", name="Resultaten vernieuwen").click()

        security.get_by_role("link", name="CVE-2026-1234").wait_for()
        assert security.get_by_role("link", name="CVE-2026-1234").get_attribute("href") == "https://nvd.nist.gov/vuln/detail/CVE-2026-1234"
        security.get_by_label("CVE, app of pakket").fill("openssl TLS")
        security.get_by_role("status").get_by_text("1 bevinding", exact=True).wait_for()
        security.get_by_label("Fix", exact=True).select_option("available")
        security.get_by_role("cell", name="1.1", exact=True).wait_for()
        security.get_by_label("Ernst", exact=True).select_option("low")
        security.get_by_text("Geen bevindingen voor deze filters.").wait_for()
        security.get_by_role("button", name="Filters wissen").click()
        security.get_by_role("status").get_by_text("3 bevindingen", exact=True).wait_for()
        security.locator(".security-filters .security-app-picker summary").click()
        security.get_by_role("button", name="Selectie wissen", exact=True).click()
        assert security.get_by_role("button", name="Exporteren als CSV").is_disabled()
        security.get_by_role("group", name="Apps selecteren").get_by_role("checkbox", name="example_app").check()
        security.get_by_role("checkbox", name="other_app").check()
        security.get_by_role("status").get_by_text("2 bevindingen", exact=True).wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as downloaded:
            security.get_by_role("button", name="Exporteren als CSV").click()
        csv_text = downloaded.value.path().read_text()
        assert "example_app;CVE-2026-1234" in csv_text
        assert "other_app;GHSA-example" in csv_text
        assert "third_app" not in csv_text
        page.once("dialog", lambda dialog: dialog.accept())
        security.get_by_role("button", name="Alle bevindingen wissen").click()
        security.get_by_text("Alle opgeslagen CVE-bevindingen zijn gewist.", exact=False).wait_for()

        navigate("network")
        page.get_by_text("Uploadteller niet beschikbaar.").wait_for()
        page.get_by_role("row").filter(has_text="Home Assistant WAN-sensoren").get_by_role("cell",name="1,02 kB",exact=True).wait_for()
        navigate("network-settings")
        assert page.locator('#navigation a[href="#migration"]').count()==0
        page.get_by_role("link",name="Migratie",exact=True).click()
        assert page.locator('#navigation a[href="#network-settings"]').get_attribute("aria-current")=="page"
        page.get_by_role("button", name="Prepare selected source").wait_for()
        page.get_by_role("link", name="Geïmporteerd verkeer bekijken").wait_for()
        navigate("health")
        page.get_by_role("img",name="DNS unanswered queries").wait_for()
        page.get_by_role("img",name="NextDNS HTTPS history").wait_for()
        navigate("incidents")
        page.get_by_role("cell",name="OpenWrt").wait_for()
        page.get_by_label("Filter diagnostic source").select_option("OpenWrt")
        assert page.get_by_role("cell",name="NextDNS").count()==0
        page.get_by_label("Filter diagnostic source").select_option("")
        page.get_by_label("Filter diagnostic status").select_option("attention")
        assert page.get_by_role("cell",name="NextDNS").count()==0
        assert page.locator("#version").inner_text()=="0.2.0-beta.8"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
        page.close()
    page = browser.new_page(viewport={"width": 390, "height": 844})
    def cutover_route(request):
        url = urlsplit(request.request.url)
        query = parse_qs(url.query)
        if url.path == "/api/bandwidth/source":
            request.fulfill(json=None)
        elif url.path == "/api/bandwidth/report" and query.get("mode") == ["auto"]:
            kind = query["kind"][0]
            chosen = query["date"][0]
            label = {"host": "eth0", "app": "Example app", "peer": "8.8.8.8", "device": "Example device",
                     "wan": "wan", "compare": "eth0"}[kind]
            bucket = chosen + "T18" if query["period"] == ["day"] else chosen
            row = {"source": label, "label": label, "rx": 4000, "tx": 500}
            if kind == "peer":
                row["lookup_ip"] = "8.8.8.8"
            request.fulfill(json={"status": "reported", "combined": True, "start": chosen, "end": chosen,
                                  "first": "2026-12-01T00", "rows": [row],
                                  "estimated_host_hours": 7 if kind == "host" else 0,
                                  "server_context": {"rx": 4000, "tx": 2680000000, "estimated_hours": 7} if kind == "app" else None,
                                  "buckets": [{"bucket": bucket, "rx": 4000, "tx": 500}],
                                  "app_history_sources": {"previous_app": {"rx": 3000, "tx": 400, "hours": 1},
                                                          "native": {"rx": 1000, "tx": 100, "hours": 1}} if kind == "app" else {}})
        else:
            route(request)

    page.route("http://cc.test/**", cutover_route)
    page.goto("http://cc.test/")
    card = page.locator(".dashboard-traffic")
    card.get_by_text("Server · historie en nieuwe metingen", exact=False).wait_for()
    card.get_by_role("img", name="Verkeer over tijd").wait_for()
    assert "7 ontbrekende serveruren" in card.get_by_role("status").inner_text()
    assert card.get_by_label("Gegevensbron").count() == 0
    initial_date = card.get_by_label("Datum", exact=True).input_value()
    for tab, heading in [("Apps", "Verkeer per app"), ("IP-adressen", "Verkeer per IP-adres"),
                         ("Apparaten", "Verkeer per apparaat")]:
        card.get_by_role("button", name=tab, exact=True).click()
        card.get_by_role("heading", name=heading).wait_for()
        assert card.get_by_label("Datum", exact=True).input_value() == initial_date
        assert "historie en nieuwe metingen" in card.get_by_role("status").inner_text()
        if tab == "Apps":
            assert card.get_by_label("Gegevensbron").count() == 0
            card.get_by_role("heading", name="Serververkeer in dezelfde periode").wait_for()
            assert "Inclusief eerdere appmetingen (onbevestigd)" in card.get_by_role("status").inner_text()
            card.get_by_role("img", name="Verkeer over tijd").wait_for()
        if tab == "IP-adressen":
            card.get_by_role("button", name="IP-info opvragen voor 8.8.8.8").click()
            card.get_by_role("cell", name="AS15169 · Google LLC · google.com").wait_for()
    card.get_by_role("button", name="Maand", exact=True).click()
    card.get_by_role("img", name="Verkeer over tijd").wait_for()
    card.get_by_role("button", name="OpenWrt WAN", exact=True).click()
    card.get_by_role("status").get_by_text("OpenWrt WAN · historie en nieuwe metingen", exact=False).wait_for()
    card.get_by_role("button", name="Server", exact=True).click()
    card.get_by_role("status").get_by_text("Server · historie en nieuwe metingen", exact=False).wait_for()
    browser.close()

"""Endpoint contracts and opt-in browser acceptance checks."""

import os
import threading
from app import app


def test_workspace():
    client = app.test_client()
    assert b"InsightGuard" in client.get("/").data
    assert len(client.get("/api/meta").json["days"]) > 500
    assert client.get("/api/case").json["case"]["after"]["orders"] > 0
    assert (
        client.get("/api/case?corruption=number").json["report"]["status"] == "Rejected"
    )
    assert client.get("/api/case?simulated=yes").json["case"]["reversal"]
    assert client.get("/api/history?method=absent").status_code == 400
    assert client.get("/api/history?metric=orders").json[0]["method"] == "Seasonal"
    assert client.get("/api/lab?duration=35").status_code == 400
    assert len(client.get("/api/lab?scenario=region").json["results"]) == 5
    assert len(client.get("/api/evaluation").json["summary"]) == 5


if os.getenv("INSIGHT_BROWSER") == "1":

    def test_browser():
        from playwright.sync_api import sync_playwright
        from werkzeug.serving import make_server

        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            tab = browser.new_page(viewport={"width": 1440, "height": 960})
            errors = []
            tab.on("pageerror", lambda x: errors.append(str(x)))
            tab.set_default_timeout(4000)
            tab.goto(f"http://127.0.0.1:{server.server_port}")

            def check(key, selector):
                tab.click(f'nav a[href="#{key}"]')
                tab.wait_for_selector(selector)
                assert not errors

            def capture(key):
                tab.wait_for_timeout(250)
                if os.getenv("SCREENSHOTS"):
                    tab.screenshot(path=f"docs/{key}.png")

            tab.wait_for_selector("#series .main-svg")
            capture("overview")
            tab.click("[data-page=investigation]")
            tab.wait_for_selector("#bridge .main-svg")
            capture("investigation")
            check("composition", "#weights")
            tab.click("#reversal")
            tab.wait_for_selector("text=Strict reversal", strict=False)
            check("explorer", "#series")
            tab.select_option("#method", "MAD")
            tab.wait_for_selector("h2:has-text('MAD')")
            check("lab", "#experiment")
            tab.select_option("#scenario", "category")
            tab.wait_for_selector("#segment")
            tab.fill("#seed", "27")
            tab.click("#settings button")
            tab.wait_for_selector("#experiment")
            check("evaluation", "#recall")
            check("analyst", "#exportReport")
            tab.select_option("#corruption", "cause")
            tab.wait_for_selector(".badge.negative")
            check("methods", ".prose")
            browser.close()
        server.shutdown()

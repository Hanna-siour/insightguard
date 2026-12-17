"""Opt-in Chrome parity and user-flow tests for local builds or a live demo."""

import os
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from diagnostics import investigate


@pytest.mark.skipif(
    not os.getenv("TEST_PAGES"), reason="Build with python pages.py first"
)
def test_pages():
    from playwright.sync_api import sync_playwright

    url = os.getenv("DEMO_URL")
    if not url:
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory="public")
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        tab = browser.new_page(viewport={"width": 1440, "height": 950})
        errors = []
        tab.on("pageerror", lambda e: errors.append(str(e)))
        tab.set_default_timeout(30000)
        tab.goto(url, wait_until="domcontentloaded", timeout=60000)
        tab.wait_for_selector("#series .main-svg", timeout=65000)
        assert "152,654" in tab.inner_text("#content")
        for start, end, lag, dim in [
            ("2017-11-24", "2017-11-24", 7, "state"),
            ("2018-05-23", "2018-05-23", 7, "category"),
            ("2018-07-13", "2018-07-19", 7, "kind"),
            ("2018-03-01", "2018-03-31", 28, "state+kind"),
            ("2018-08-31", "2018-08-31", 7, "state+category"),
            ("2018-01-01", "2018-06-30", 181, "state"),
        ]:
            expected = investigate(start, end, lag, dim)
            observed = tab.evaluate(
                "async args => (await window.pagesDemo.get('case',args)).case",
                dict(start=start, end=end, lag=lag, dimension=dim),
            )
            for field in ("before", "after", "shapley", "log", "within", "mix"):
                assert observed[field] == pytest.approx(expected[field], abs=1e-6)
            for field in ("quality", "reversal", "ref_start", "ref_end"):
                assert observed[field] == expected[field]
            byname = {r["name"]: r for r in observed["segments"]}
            assert len(byname) == len(expected["segments"])
            for row in expected["segments"]:
                for k in ("change", "q", "w0", "w1", "m0", "m1"):
                    assert byname[row["name"]][k] == pytest.approx(row[k], abs=1e-7)

        def visit(page, selector):
            tab.click(f'nav a[href="#{page}"]')
            tab.wait_for_selector(selector)

        tab.click("[data-page=investigation]")
        tab.wait_for_selector("#bridge .main-svg")
        visit("composition", "#weights")
        tab.click("#reversal")
        tab.wait_for_selector("text=Strict reversal", strict=False)
        visit("explorer", "#series")
        tab.select_option("#method", "MAD")
        tab.wait_for_selector("h2:has-text('MAD')")
        visit("lab", "#experiment")
        tab.select_option("#scenario", "shift")
        tab.select_option("#duration", "14")
        tab.select_option("#magnitude", "0.8")
        tab.select_option("#start", "2018-07-25")
        tab.wait_for_selector("text=438,690.33", strict=False)
        tab.select_option("#scenario", "region")
        tab.wait_for_selector("#segment")
        visit("evaluation", "#recall")
        visit("analyst", "#exportReport")
        tab.select_option("#corruption", "cause")
        tab.wait_for_selector("text=Report withheld", strict=False)
        visit("methods", ".prose")
        tab.set_viewport_size({"width": 390, "height": 844})
        tab.click("#menu")
        visit("overview", "#series .main-svg")
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
        browser.close()
    if not os.getenv("DEMO_URL"):
        server.shutdown()

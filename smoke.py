"""Exercise a fresh server through loopback, including optional browser checks."""

from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import json, sys, shutil
from server import Handler, ThreadingHTTPServer
from test_engine import cases, packet, score

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}"


def post(data):
    req = Request(
        base + "/api/context-war",
        json.dumps(data).encode(),
        {"Content-Type": "application/json"},
    )
    return json.load(urlopen(req, timeout=5))


for docs, label, *gold in cases:
    out = post(packet(docs))
    assert (
        set(out) == {"decision", "evidence"} and score(out, docs, label, *gold) == 100
    )
try:
    post({})
except HTTPError as e:
    assert e.code == 400
else:
    raise AssertionError("Invalid input accepted")
print(len(cases), "HTTP cases + malformed input passed")
if "--browser" in sys.argv:
    from playwright.sync_api import sync_playwright, expect

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=__import__("os").getenv("CHROME"))
        page = browser.new_page()
        page.goto(base)
        for i, label in enumerate(
            [
                "Eligible",
                "Ineligible",
                "Insufficient info",
                "Ineligible",
                "Insufficient info",
            ]
        ):
            page.locator("select").select_option(str(i))
            expect(page.locator("#decision")).to_have_text(label)
        page.set_viewport_size({"width": 375, "height": 810})
        page.locator("#only").check()
        expect(page.locator("article")).to_have_count(1)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#edit").click()
        page.locator("textarea").fill("{}")
        page.locator("#run").click()
        expect(page.locator("#error")).to_contain_text("case_id")
        browser.close()
        print("Browser checks passed")
server.shutdown()

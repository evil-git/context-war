"""Exercise the editor, counterfactual, source links and export in real Chromium."""

import os, json
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from server import Handler, ThreadingHTTPServer


def verify(page, base):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    el = page.locator
    page.goto(base)
    expect(el("#decision")).to_have_text("Eligible")
    el("#guide").click()
    expect(el("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    el("#only").check()
    expect(el("article")).to_have_count(3)
    el('[aria-label="Test without R-22"]').press("Enter")
    expect(el("#decision")).to_have_text("Insufficient info")
    expect(el("#ids")).to_have_text("P-04")
    expect(el("#change")).to_contain_text("Without R-22")
    expect(el("#restore")).to_be_focused()
    el("summary").click()
    el("#copy").click()
    expect(el("#copied")).to_contain_text("Response")
    with page.expect_download() as saved:
        el("#download").click()
    packet = json.loads(saved.value.path().read_text())
    assert len(packet["documents"]) == 29 and all(
        d["id"] != "R-22" for d in packet["documents"]
    )
    el("#restore").press("Enter")
    expect(el("#decision")).to_have_text("Eligible")
    expect(el("article:focus code")).to_have_text("R-22")
    el("#only").uncheck()
    el("#search").fill("8.5")
    expect(el("article code")).to_have_text("N-13")
    el('[aria-label="Test without N-13"]').focus()
    page.keyboard.press("Enter")
    expect(el("#change")).to_contain_text("Without N-13")
    expect(el("#decision")).to_have_text("Eligible")
    el("#restore").click()
    expect(el("#search")).to_have_value("8.5")
    expect(el("article:focus code")).to_have_text("N-13")
    el("#checks button").first.click()
    expect(el("article:focus code")).to_have_text("P-04")
    el("#search").fill("zzzznoresults")
    el(".empty button").click()
    expect(el("article")).to_have_count(30)
    el("#next").click()
    expect(el("#decision")).to_have_text("Ineligible")
    el("#prev").click()
    expect(el("#decision")).to_have_text("Eligible")
    for index, label, ids in [
        (3, "Ineligible", "C-12P-04"),
        (5, "Eligible", "P-04R-17"),
        (6, "Insufficient info", "P-04"),
    ]:
        el("select").select_option(str(index))
        expect(el("#decision")).to_have_text(label)
        expect(el("#ids")).to_have_text(ids)
        expect(el("article")).to_have_count(30)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if index == 3:
            el('[aria-label="Test without C-12"]').click()
            expect(el("#decision")).to_have_text("Eligible")
            el("#restore").click()
            expect(el("#decision")).to_have_text("Ineligible")
    data = {
        "caseId": "demo",
        "query": "Does Ari qualify for Ace?",
        "docs": [
            {"docId": "POL", "type": "final_policy", "content": "CGPA 7"},
            {"docId": "TRANSCRIPT", "content": "CGPA 7.7", "student": "Ari"},
            {"docId": "OLD", "content": "Draft policy CGPA 9"},
        ],
    }
    el("#edit").click()
    el("textarea").fill(json.dumps(data))
    el("#run").click()
    expect(el("#decision")).to_have_text("Eligible")
    expect(el("#ids")).to_have_text("POLTRANSCRIPT")
    expect(el("article").first).to_contain_text("final_policy")
    el('[aria-label="Test without TRANSCRIPT"]').click()
    expect(el("#decision")).to_have_text("Insufficient info")
    el("#restore").click()
    expect(el("#decision")).to_have_text("Eligible")
    assert not errors, errors


if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=s.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME"))
        for width, touch in [(1440, False), (375, True)]:
            page = browser.new_page(
                viewport={"width": width, "height": 840},
                has_touch=touch,
                is_mobile=touch,
            )
            page.set_default_timeout(6000)
            verify(page, f"http://127.0.0.1:{s.server_port}/")
            print(width, "interactions passed")
            page.close()
        browser.close()
    s.shutdown()

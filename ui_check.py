"""Optional browser regression. Set CHROME for an existing Chromium install."""
import os
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from server import Handler, ThreadingHTTPServer

def check(browser, base, width, touch=False, reduced=False):
    page = browser.new_page(viewport={"width":width,"height":850},has_touch=touch,
                            is_mobile=touch,reduced_motion="reduce" if reduced else "no-preference")
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
    page.goto(base)
    expect(page.locator("#decision")).to_have_text("Eligible")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    card=page.locator(".hero")
    assert page.locator(".scene").evaluate("e=>getComputedStyle(e).perspective")!="none"
    assert page.locator(".sheets i").last.evaluate("e=>getComputedStyle(e).transform").startswith("matrix3d")
    card.hover(position={"x":15,"y":25})
    moved=card.evaluate("e=>!!e.style.getPropertyValue('--rx')")
    assert moved==(not touch and not reduced and width>760)
    for i,label,proof in [(0,"Eligible","P-04R-17R-22"),(1,"Ineligible","P-04R-17"),
                           (3,"Ineligible","C-12P-04"),(2,"Insufficient info","P-04R-17R-23"),
                           (4,"Insufficient info","P-04")]:
        if i: page.locator("select").select_option(str(i))
        expect(page.locator("#decision")).to_have_text(label)
        expect(page.locator("#ids")).to_have_text(proof)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        chip=page.locator("#ids button").last
        key=chip.inner_text()
        chip.focus()
        page.keyboard.press("Enter")
        expect(page.locator("article:focus code")).to_have_text(key)
    page.locator("#edit").focus()
    page.keyboard.press("Enter")
    expect(page.locator("textarea")).to_be_focused()
    request=page.locator("textarea").input_value()
    page.locator("textarea").fill(request.replace("7.2","6.8"))
    page.locator("#run").click()
    expect(page.locator("#decision")).to_have_text("Ineligible")
    assert not errors,errors
    print(width,touch,reduced,"passed")
    page.close()

if __name__=="__main__":
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv("CHROME"))
        for args in [(1366,), (1280,False,True), (768,), (375,True), (320,True,True)]:
            check(browser,f"http://127.0.0.1:{server.server_port}",*args)
        browser.close()
    server.shutdown()

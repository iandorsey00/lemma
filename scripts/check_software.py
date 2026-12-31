"""Optional phone-sized browser checks with an existing Playwright installation."""
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / "trusted_phone"


def exercise(browser, language):
    page = browser.new_page(viewport={"width": 375, "height": 667}, is_mobile=True, has_touch=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    version = "v0.8.0-rc.1"
    confirmation = dict(confirm=version, token="fixture", target="web", action="install", commit="a"*40)
    info = dict(channel="stable", channels=["stable", "rc"], current="v0.7.3", phase="idle", busy=False)
    installs = []
    disconnected = []

    def handle(route):
        path = route.request.url.split("/")[-1]
        if path in ("", "app.js", "style.css"):
            return route.fulfill(path=ROOT / (path or language + "index.html"))
        body = route.request.post_data_json
        if path in ("pair", "resume"):
            return route.fulfill(json={"name": "Demo"})
        if path == "challenge":
            return route.fulfill(json={"nonce": "fixture"})
        if path == "channel":
            info.update(channel=body["channel"])
        if path == "updates":
            release = dict(version=version, commit="a"*40, date="2026-01-01",
                           en="Review <img src=x>", zh="审核 <img src=x>")
            return route.fulfill(json=dict(info, release=release, confirmation=confirmation))
        if path == "install":
            installs.append(body)
            info.update(phase="restarting", busy=True)
            return route.fulfill(json={"accepted": True})
        if path == "software" and info["busy"]:
            if not disconnected:
                disconnected.append(True)
                return route.abort()
            route.fulfill(json=info)
            info.update(phase="completed", busy=False, current=version)
            return
        route.fulfill(json=info)

    page.route("**/*", handle)
    page.goto("https://demo.invalid/")
    page.fill("#code", "0123456789")
    page.click("#pair button")
    page.click("#update")
    page.select_option("#channel", "rc")
    page.wait_for_function("document.querySelector('#channel').value === 'rc' && !document.querySelector('#channel').hidden")
    page.click("#actions button:first-child")
    page.wait_for_selector("#review")
    assert ("审核" if language else "Review") in page.inner_text("#changes")
    assert page.locator("#review img").count() == 0
    assert page.evaluate("el('software').scrollWidth <= el('software').clientWidth")
    page.click("#actions button:last-child")
    assert not installs
    page.click("#actions button:first-child")
    page.wait_for_selector("#review")
    page.click("#actions button:first-child")
    page.wait_for_function("document.querySelector('#versions').innerText.includes('v0.8.0-rc.1')", timeout=15000)
    assert disconnected and installs == [confirmation], installs
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as runtime:
        engine = sys.argv[1] if len(sys.argv) > 1 else "webkit"
        browser = getattr(runtime, engine).launch(executable_path=sys.argv[2] if len(sys.argv) > 2 else None)
        for locale in ("", "zh-Hans/"):
            exercise(browser, locale)
            print(engine, locale or "en", "passed")
        browser.close()

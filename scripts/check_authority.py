"""Optional Chromium virtual passkey check. No listener, network or release keys."""
import base64
import json
from pathlib import Path
import secrets
import subprocess
import sys
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://signer.invalid"


def exercise(browser, language):
    page = browser.new_page(viewport={"width": 375, "height": 667}, is_mobile=True,
                            has_touch=True, locale=language)
    cdp = page.context.new_cdp_session(page)
    cdp.send("WebAuthn.enable")
    cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {
        "protocol": "ctap2", "transport": "internal", "hasResidentKey": True,
        "hasUserVerification": True, "isUserVerified": True,
        "automaticPresenceSimulation": True}})
    config = {"origin": ORIGIN}
    challenge = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    assertions = []
    proofs = []
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def route(request):
        path = request.request.url.split("/")[-1]
        if path in ("", "style.css", "review.js"):
            return request.fulfill(path=ROOT/"authority"/(path or "index.html"))
        body = request.request.post_data_json
        if path == "enroll":
            config.update(body)
        elif path == "mode":
            return request.fulfill(json={"setup": "credential" not in config})
        elif path == "probe":
            return request.fulfill(json={"credential": config["credential"], "challenge": challenge})
        elif path == "proof":
            proofs.append(body)
            return request.fulfill(json={"verified": True})
        elif path == "history":
            return request.fulfill(json=[])
        elif path == "review":
            proposal = dict(pr=2, tag="v0.7.3", sha="a"*40, base="b"*40, repository="sample/demo",
                            manifest={"en": "Release <img>", "zh": "版本 <img>"}, ci=[],
                            files=[], sensitive=[], dependencies=[], minimumUpdater="v0.7.1",
                            rollback="manual", channel="stable")
            return request.fulfill(json=dict(proposal=proposal, digest="c"*64, expires=2000000000,
                                             challenge=challenge, credential=config["credential"]))
        elif path == "approve":
            assertions.append(body["assertion"])
            return request.fulfill(json={"tag": "v0.7.3", "id": "d"*40})
        request.fulfill(json={})

    page.route("**/*", route)
    page.goto(ORIGIN)
    page.click("#enroll")
    page.wait_for_selector("#enroll", state="hidden")
    page.reload()
    page.click("#probe")
    page.wait_for_function("document.querySelector('#status').textContent.length > 0")
    assert len(proofs) == 1 and not assertions
    page.fill("#pr", "2")
    page.click("#review")
    page.wait_for_selector("#proposal")
    assert ("版本" if language.startswith("zh") else "Release") in page.inner_text("#notes")
    assert page.locator("#notes img").count() == 0
    assert page.evaluate("document.documentElement.scrollWidth") == 375
    page.click("#approve")
    page.wait_for_selector("#proposal", state="hidden")
    assert len(assertions) == 1 and not errors, errors
    subprocess.run(["node", "--input-type=module", "-e", """
      import {verifyApproval} from './authority/signing.mjs';
      import {readFileSync} from 'node:fs';
      verifyApproval(...JSON.parse(readFileSync(0)));
    """], input=json.dumps([config, challenge, assertions[0]]).encode(), cwd=ROOT, check=True)
    print(language, "passkey verification passed")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=sys.argv[1] if len(sys.argv) > 1 else None)
        for locale in ("en-US", "zh-CN"):
            exercise(browser, locale)
        browser.close()

"""Phone-sized Web Crypto client, actual paired routes and SQLite, no listener or model."""
import base64
import json
import subprocess
import secrets
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch
from playwright.sync_api import sync_playwright
from browser_fixture import dispatch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import history
from remote_chat import Rejected
from remote_settings import manage
from trusted import Registry, Trusted

ORIGIN = "https://fixture.invalid"


def verify(key, signature, message):
    # Native CryptoKit is tested in macOS CI. Check the same wire signature on Linux.
    subprocess.run(["node", "-e", """
        const {createPublicKey,verify}=require('node:crypto');
        const [pub,sig,msg]=JSON.parse(require('node:fs').readFileSync(0));
        const raw=Buffer.from(pub,'base64');
        const key=createPublicKey({format:'jwk',key:{kty:'EC',crv:'P-256',
          x:raw.subarray(1,33).toString('base64url'),y:raw.subarray(33).toString('base64url')}});
        if(!verify('sha256',Buffer.from(msg,'base64'),{key,dsaEncoding:'ieee-p1363'},Buffer.from(sig,'base64')))
          process.exit(1);
    """], input=json.dumps([key, signature, base64.b64encode(message).decode()]).encode(), check=True)


def run(browser, locale, root):
    page = browser.new_page(viewport={"width": 375, "height": 667}, is_mobile=True, has_touch=True)
    errors, dropped = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept())
    registry = Registry(root)
    session = Trusted("demo", ORIGIN, "Demo", None, registry)
    desktop = history.Store(root, "personal")
    china = locale == "zh-Hans"


    def handle(route):
        request = route.request
        path = dispatch(route, ORIGIN, locale)
        if path is None:
            return
        if path == "/challenge":
            return route.fulfill(json=session.challenge())
        headers = request.headers
        try:
            reply = session.signed(path, request.post_data_buffer, headers["x-lemma-key"],
                                   headers["x-lemma-signature"], headers["x-lemma-nonce"])
            if path == "/live" and request.post_data_json["op"] == "start":
                return route.abort()
            if path == "/history" and request.post_data_json["op"] == "send" and not dropped:
                dropped.append(True)
                return route.abort()
            return route.fulfill(json=reply)
        except Rejected as exc:
            return route.fulfill(status=exc.status, json={})

    def answer(*args):
        if args[1]["question"] == "Test validation" and history.model.ACTIVE_PLAN.get().choice == "fast":
            raise history.conversation.TranslationError("polarity")
        history.model.ACTIVE_STREAM.get().write("Hello")
        if args[1]["question"] == "Wait for cancellation":
            for _ in range(500):
                if history.model.ACTIVE_STREAM.get().cancelled():
                    raise InterruptedError
                time.sleep(.02)
        time.sleep(.15)
        return "# Example\n**蓝色** <img src=x>\n```py\nprint(1)\n```\n|A|B|\n|-|-|\n|1|2|"

    page.route("**/*", handle)
    with patch("trusted.verify", verify), patch.object(history.model, "chat", side_effect=answer) as chat:
        page.goto(ORIGIN)
        assert page.evaluate("""async()=>Promise.all(['/app.webmanifest','/touch.png',
            '/unknown.png','/pair','/resume','/app.js?unknown'].map(async p=>(await fetch(p)).status))""") == [
                200,200,404,404,404,404]
        assert page.evaluate("""async()=>(await fetch('/resume',{method:'POST',body:'{}'})).status""")==401
        page.fill("#code", registry.invite())
        page.click("#pair button")
        page.wait_for_selector("#chat")
        second=browser.new_page(viewport={"width":1440,"height":900})
        second.route("**/*",handle)
        second.on("dialog",lambda d:d.accept())
        second.goto(ORIGIN)
        second.fill("#code",registry.invite("Notebook"))
        second.click("#pair button")
        second.wait_for_selector("#chat")
        assert second.is_hidden("#historyButton")
        second.click("#settingsButton")
        assert "Notebook" in second.inner_text("#device")
        second.click("#end")
        second.wait_for_selector("#pairing")
        second.close()
        page.reload()
        page.wait_for_selector("#chat")
        assert page.is_hidden("#historyButton")
        assert ("临时" if china else "Temporary") in page.inner_text("#titleBar")
        assert page.inner_text("#chosen") == ("高质量" if china else "Quality")
        page.click("#models summary")
        page.select_option("#preference", "fast")
        page.click("#saveDefault")
        page.click("#models summary")
        page.fill("#question", "Test validation")
        page.click("#chat button")
        page.get_by_text("使用高质量重试" if china else "Retry with Quality", exact=True).click()
        page.wait_for_selector("#log table")
        assert page.inner_text("#chosen") == ("高质量" if china else "Quality")
        page.reload()
        page.wait_for_selector("#chat")
        assert page.inner_text("#chosen") == ("快速" if china else "Fast")
        page.fill("#question", "Example")
        page.click("#chat button")
        page.wait_for_selector("#log table")
        assert not desktop.path.exists()
        assert page.locator("#log img").count() == 0
        # Reload must clean up even when pagehide could not send the signed clear.
        page.evaluate("cleanupPost=null")
        page.reload()
        page.wait_for_selector("#chat")
        assert all(s.job is None for s in session.sessions.values())
        assert page.inner_text("#log") == ""
        page.fill("#question", "Wait for cancellation")
        page.click("#chat button")
        page.wait_for_selector("#log .reply span")
        page.click("#stop")
        page.wait_for_function("!liveKey && !sessionStorage.getItem(cleanupKey)")
        assert all(s.job is None for s in session.sessions.values())
        assert "Hello" not in page.inner_text("#log")
        assert ("已停止" if china else "Stopped") in page.inner_text("#log")
        page.fill("#question", "Navigation")
        page.click("#chat button")
        page.wait_for_selector("#log table")
        page.wait_for_function("!!cleanupPost")
        page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
        for _ in range(100):
            page.wait_for_timeout(25)
            if all(s.job is None for s in session.sessions.values()):
                break
        assert all(s.job is None for s in session.sessions.values()) and not page.inner_text("#log")
        page.reload()
        page.wait_for_selector("#chat")
        chat.reset_mock()
        state = manage(registry, {"action": "status"})
        manage(registry, dict(action="history", revision=state["revision"], generation=state["generation"],
                              history=list(history.RIGHTS)))
        first = desktop.request(dict(op="create", token=secrets.token_hex(16)))
        desktop.request(dict(op="send", token=secrets.token_hex(16), id=first["id"],
                             rev=1, text="Example 旅行"))
        page.reload()
        page.wait_for_selector("#historyButton")
        assert page.input_value("#preference") == "fast"
        page.click("#historyButton")
        page.wait_for_selector(".openChat")
        # Late close dispatched after reopening used to wipe the newer list.
        page.evaluate("el('drawer').dispatchEvent(new Event('close'))")
        assert page.locator(".openChat").count()==1
        def visibility(hidden):
            page.evaluate("""hidden=>{
                Object.defineProperty(document,'hidden',{configurable:true,value:hidden});
                document.dispatchEvent(new Event('visibilitychange'));
            }""", hidden)
        visibility(True)
        assert not page.locator(".openChat").count()
        extra=desktop.request(dict(op="create", token=secrets.token_hex(16)))
        desktop.request(dict(op="rename",id=extra["id"],rev=extra["rev"],title="同步 Fictional"))
        visibility(False)
        page.wait_for_function("el('matches').textContent.includes('同步 Fictional')",timeout=4500)
        # A stale or removed conversation may fail even when read is still granted.
        page.evaluate("errorMessage(Error('403'))")
        page.wait_for_selector("#historyButton",timeout=6500)
        def rights(values):
            state=manage(registry,dict(action="status"))
            manage(registry,dict(action="history",revision=state["revision"],
                                 generation=state["generation"],history=values))
        page.click("#historyButton")
        page.wait_for_selector(".openChat")
        visibility(True)
        rights([])
        visibility(False)
        page.wait_for_function("!checking&&!el('chat').hidden&&el('historyButton').hidden")
        assert not page.locator(".openChat").count()
        rights(list(history.RIGHTS))
        page.evaluate("window.dispatchEvent(new Event('focus'))")
        page.wait_for_selector("#historyButton",timeout=6000)
        page.click("#historyButton")
        page.fill("#find", "蓝色")
        page.wait_for_selector(".openChat")
        assert page.evaluate("el('drawer').scrollWidth <= el('drawer').clientWidth")
        page.click(".openChat")
        page.wait_for_selector("#log pre")
        assert not page.locator("#log img").count()
        page.click("#log > button:first-child")
        page.wait_for_function("!document.querySelector('#question').disabled")
        page.click("#models summary")
        page.select_option("#preference", "automatic")
        page.wait_for_function("selected.preference==='automatic' && !submitting")
        assert desktop.request(dict(op="read", id=first["id"]))["preference"] == "automatic"
        page.click("#models summary")
        page.fill("#question", "Continue")
        page.click("#chat button")
        page.wait_for_function("document.querySelectorAll('#log table').length===2")
        assert dropped and chat.call_count == 2 and page.input_value("#question") == ""
        rows = desktop.request(dict(op="read", id=first["id"]))["turns"]
        assert len(rows) == 2 and rows[-1]["question"] == "Continue"
        assert len(chat.call_args.args[1]["history"]) == 1
        assert page.evaluate("document.documentElement.scrollWidth===375")
        assert page.is_hidden("#memoryButton")
        with patch.object(history.conversation,"PROFILE",root/"config"/"profile"):
            history.review_memory(root,"personal",dict(op="enable",rev=0,confirm="enable"))
            draft = desktop.request(dict(op="create", token=secrets.token_hex(16)))
            desktop.request(dict(op="send", id=draft["id"], rev=draft["rev"],
                                 token=secrets.token_hex(16), text="记住我偏好咖啡。" if china else "Remember that I prefer coffee."))
            for action, values in (("access",["memories"]),("memory",["read","write"])):
                state = manage(registry, {"action":"status"})
                manage(registry, dict(action=action, generation=state["generation"], revision=state["revision"],
                                      **{action:values}))
            page.reload()
            page.click("#settingsButton")
            page.click("#memoryButton")
            page.get_by_text("编辑并记住" if china else "Edit & remember",exact=True).click()
            page.fill("#memoryEdit textarea","我偏好拿铁。" if china else "I prefer lattes.")
            page.click("#memoryEdit button[type=submit]")
            page.get_by_text("忘记" if china else "Forget",exact=True).wait_for()
            assert len(history.memory.Memory("personal").load()["items"]) == 1
            assert page.evaluate("el('memoryPanel').scrollWidth<=el('memoryPanel').clientWidth")
            page.get_by_text("忘记" if china else "Forget",exact=True).click()
            page.click("#memoryEdit button[type=submit]")
            page.get_by_text("暂无记录" if china else "Nothing to review",exact=True).wait_for()
            assert not history.memory.Memory("personal").load()["items"]
            # Both Studio cases must disappear from the paired view and from the
            # form if the laptop changes the record or withdraws approval rights.
            def change(op, **fields):
                current=history.memory.Memory("personal").raw()
                history.review_memory(root,"personal",dict(op=op,rev=current["revision"],confirm=op,**fields))
            change("add",text="Winter tea",category="knowledge")
            page.wait_for_selector("#memoryRows article",timeout=12000)
            assert "Winter tea" in page.inner_text("#memoryRows")
            page.get_by_text("编辑" if china else "Edit",exact=True).click()
            record=next(iter(history.memory.Memory("personal").raw()["items"]))
            change("edit",id=record,text="Winter tea",category="inference")
            page.wait_for_selector("#memoryEdit",state="detached",timeout=12000)
            assert "Winter tea" not in page.inner_text("#memoryRows")
            change("add",text="Summer tea",category="knowledge")
            page.get_by_text("编辑" if china else "Edit",exact=True).click()
            state=manage(registry,{"action":"status"})
            manage(registry,dict(action="memory",generation=state["generation"],revision=state["revision"],memory=[]))
            page.click("#memoryEdit button[type=submit]")
            page.wait_for_selector("#memoryEdit",state="detached")
            assert "Summer tea" not in page.inner_text("#memoryRows")
            assert len(history.memory.Memory("personal").raw()["items"])==2
            if page.is_visible("#memoryClose"):
                page.click("#memoryClose")
        page.click("#historyButton")
        page.wait_for_selector(".openChat")
        page.locator(".openChat").first.click()
        registry.revoke()
        page.wait_for_selector("#pairing", timeout=10000)
        assert page.inner_text("#log") == ""
        assert not errors, errors
    page.close()
    print(locale or "en", "pair, temporary, search, continuation, disconnect and revoke passed")


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=sys.argv[1])
        for language in ("", "zh-Hans"):
            with tempfile.TemporaryDirectory() as tmp:
                run(browser, language, Path(tmp).resolve())
        browser.close()

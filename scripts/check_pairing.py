"""Exercise the actual pairing client with disposable browser profiles and registry."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import tempfile
from unittest.mock import patch
from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

from browser_fixture import dispatch, PUBLIC, HEADERS
from check_history import verify, ORIGIN
from trusted import Registry, Trusted, active_devices
from remote_chat import Rejected


class Fixture:
    def __init__(self, root):
        self.db = Registry(root)
        self.worker = Trusted("demo", ORIGIN, "Fixture", None, self.db)
        self.posts = []
        self.drop = False
        self.assets = dict(PUBLIC)
        self.errors = []

    def route(self, route, locale):
        req = route.request
        path = dispatch(route, ORIGIN, locale, assets=self.assets)
        if not path:
            return
        self.posts.append(path)
        if path == "/challenge":
            return route.fulfill(json=self.worker.challenge())
        try:
            result = self.worker.signed(path, req.post_data_buffer, *(req.headers[k] for k in HEADERS))
        except Rejected as exc:
            return route.fulfill(status=exc.status, json={})
        if path == "/pair" and self.drop:
            return route.abort()
        return route.fulfill(json=result)

    def page(self, context, locale=""):
        page = context.new_page()
        page.set_default_timeout(16000)
        page.on("pageerror", lambda _: self.errors.append("unhandled"))
        page.on("dialog", lambda dialog: dialog.accept())
        page.route("**/*", lambda route: self.route(route, locale))
        page.goto(ORIGIN)
        return page

    def inject(self, source):
        worker, kind = PUBLIC['/pairing.js']
        self.assets['/pairing.js'] = (source.encode()+b'\n'+worker, kind)

    def devices(self):
        with self.db.locked() as state:
            return [d["generation"] for d in active_devices(state)]


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory() as root, patch('trusted.verify', verify):
        f = Fixture(Path(root))
        yield f
        assert not f.errors


def attempt(page, code):
    page.fill("#code", code)
    page.click("#pair button")


def failure(browser, script, stage, locale="", stuck=False):
    with fixture() as f:
        f.inject(script)
        code = f.db.invite()
        before = f.db.path.read_bytes()
        page = f.page(browser, locale)
        if stage!='open':
            attempt(page, code)
        if stuck:
            # Synchronous stall is inside a worker. The page can still paint.
            assert page.evaluate("new Promise(r=>requestAnimationFrame(()=>r(true)))")
        page.wait_for_selector('#checkTrust')
        message = page.inner_text("#status")
        assert ("请" if locale else "browser") in message
        assert '['+stage+']' in message and code not in message and 'fixture-detail' not in message
        assert page.input_value("#code") == ""
        assert not page.is_visible("#pair")
        assert not f.posts and f.db.path.read_bytes() == before
        page.close()
        print("Fail closed", stage, locale or 'en', flush=True)


def recovery(browser):
    with fixture() as f:
        f.drop = True
        profile = browser.new_context()
        page = f.page(profile)
        other = f.page(profile)
        other.wait_for_selector('#pair')
        invitation = f.db.invite()
        initial = f.db.path.read_bytes()
        attempt(page, invitation)
        try:
            page.wait_for_selector('#checkTrust')
        except BrowserTimeout:
            # The renderer may be blocked. Inspect only the simulated Mac's state.
            print("No recovery UI within deadline. Challenges:", f.posts.count('/challenge'),
                  "pair attempts:", f.posts.count('/pair'),
                  "registry unchanged:", initial == f.db.path.read_bytes(), flush=True)
            raise
        assert '[response]' in page.inner_text("#status")
        ids = f.devices()
        assert len(ids)==1
        # An old form in another tab may not replace a committed key.
        code = f.db.invite()
        before = f.db.path.read_bytes()
        attempt(other, code)
        other.wait_for_selector('#checkTrust')
        assert '[changed]' in other.inner_text('#status')
        assert f.db.path.read_bytes()==before
        page.reload()
        page.wait_for_selector('#chat')
        other.click('#checkTrust')
        other.wait_for_selector('#chat')
        assert f.devices()==ids and f.posts.count('/pair')==1
        assert page.evaluate('typeof slots[0]==="string" && !slots[1]')
        page.close()
        other.close()
        profile.close()
        print("Lost acknowledgement, stale tab and reload passed", flush=True)


def interrupted(browser):
    with fixture() as f:
        # Simulate a crash after commit but before the independent reader.
        f.inject("""const post=self.postMessage.bind(self);
self.postMessage=(m)=>{if(typeof m.value==='string')return post({id:m.id,failed:true});post(m)};""")
        code = f.db.invite()
        before = f.db.path.read_bytes()
        page = f.page(browser)
        attempt(page, code)
        page.wait_for_selector('#checkTrust')
        assert not f.posts and f.db.path.read_bytes()==before
        f.assets = dict(PUBLIC)
        page.reload()
        page.wait_for_selector('#pair')
        assert '/pair' not in f.posts
        attempt(page, code)
        page.wait_for_selector('#chat')
        assert f.posts.count('/pair')==1 and len(f.devices())==1
        page.close()
        print("Interrupted commit acknowledgement passed", flush=True)


def persistent(engine, settings):
    with fixture() as f, tempfile.TemporaryDirectory() as profile:
        context = engine.launch_persistent_context(profile, **settings)
        page = f.page(context)
        attempt(page, f.db.invite())
        page.wait_for_selector("#chat")
        ids = f.devices()
        context.close()
        context = engine.launch_persistent_context(profile, **settings)
        page = f.page(context)
        page.wait_for_selector('#chat')
        assert len(ids)==1 and f.devices()==ids and f.posts.count('/pair')==1
        # Exercise the bootstrap reader's slot and CryptoKey API after restart.
        # Compare only inside the browser. No key or signature enters test logs.
        assert page.evaluate("""async()=>{
          const open=indexedDB.open('lemma-trust',1);
          const pair=await new Promise((resolve,reject)=>{
            open.onerror=reject;
            open.onsuccess=()=>{
              const read=open.result.transaction('keys').objectStore('keys').get('browser');
              read.onsuccess=()=>resolve(read.result);
              read.onerror=reject;
              open.result.close();
            };
          });
          const raw=await crypto.subtle.exportKey('raw',pair.publicKey);
          const msg=crypto.getRandomValues(new Uint8Array(32));
          const alg={name:'ECDSA',hash:'SHA-256'};
          const signature=await crypto.subtle.sign(alg,pair.privateKey,msg);
          return pair.privateKey.extractable===false &&
            btoa(String.fromCharCode(...new Uint8Array(raw)))===slots[0] &&
            await crypto.subtle.verify(alg,pair.publicKey,signature,msg);
        }""")
        context.close()
        print("Same identity after fresh browser process passed", flush=True)


def legacy(browser, slot):
    with fixture() as f:
        page = f.page(browser)
        page.wait_for_selector("#pair")
        # Old clients saved both CryptoKeys. Only the public point leaves the page.
        key = page.evaluate("""async slot=>{
          const pair=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
          const req=indexedDB.open('lemma-trust',1);
          await new Promise((resolve,reject)=>{
            req.onsuccess=()=>{
              const tx=req.result.transaction('keys','readwrite');
              tx.objectStore('keys').put(pair,slot);
              tx.oncomplete=()=>{req.result.close();resolve()};
              tx.onabort=reject;
            };req.onerror=reject;
          });
          return btoa(String.fromCharCode(...new Uint8Array(await crypto.subtle.exportKey('raw',pair.publicKey))));
        }""",slot)
        original = f.db.enroll(f.db.invite(),key)
        page.reload()
        page.wait_for_selector('#chat')
        assert f.devices()==[original['generation']] and '/pair' not in f.posts
        page.close()
        print("Legacy slot resumed",slot,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine',choices=['webkit','chromium'],default='chromium')
    parser.add_argument('--executable')
    options=parser.parse_args()
    with sync_playwright() as pw:
        engine=getattr(pw,options.engine)
        settings=dict(executable_path=options.executable)
        browser=engine.launch(**settings)
        failure(browser, "IDBObjectStore.prototype.put=()=>{throw Error('fixture-detail')}",'write')
        failure(browser, "IDBObjectStore.prototype.put=function(){const tx=this.transaction;queueMicrotask(()=>tx.abort())}",'commit','zh-Hans')
        failure(browser, "IDBObjectStore.prototype.put=()=>{for(;;){}}",'write-timeout',stuck=True)
        failure(browser, "IDBObjectStore.prototype.put=()=>{}",'verify','zh-Hans')
        failure(browser, "indexedDB.open=()=>{throw Error('fixture-detail')}",'open')
        recovery(browser)
        interrupted(browser)
        for slot in ('browser','pending'):
            legacy(browser,slot)
        browser.close()
        persistent(engine,settings)

"""Isolated layout, interaction and timing fixtures. No listener, account or live model."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright
from browser_fixture import dispatch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from remote_service import home_assets

BEFORE = "54480df16cefb9934e1cd5684855883783930b84"


def exercise(browser, cn, screenshots, before=False, desktop=False):
    locale = "zh-Hans" if cn else "en"
    page = browser.new_page(viewport=dict(width=1440,height=900) if desktop else dict(width=390,height=844),
                            is_mobile=not desktop,has_touch=not desktop,
                            timezone_id="UTC", locale=locale, color_scheme="light")
    page.set_default_timeout(8000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.dismiss())
    assets = home_assets()
    brand = "松间" if cn else "Juniper"
    grant = dict(name=brand,device="Notebook" if desktop else "Phone",expires=1800000000,history=["read","write","organize","delete","export"],memory=True,
                 access=["memories","documents"], logo=base64.b64encode(assets["/touch.png"][0]).decode())
    def turn(i):
        return dict(id=str(i),seq=i,created=1780315200+i,choice="quality",status="completed",
                    question="帮我安排一个轻松的周日早晨。" if cn else "Plan a quiet Sunday morning for me.",
                    answer=("### 河边的早晨\n先散步，再慢慢吃早餐。\n- **08:30** 沿着河岸走走。\n- **09:15** 去面包店喝杯茶。\n- **10:00** 找个靠窗的座位读书。" if cn else
                            "### A morning by the river\nStart with a walk and leave the rest unhurried.\n- **8:30** Walk along the river path.\n- **9:15** Stop for tea at the bakery.\n- **10:00** Read by the window."))
    row = dict(id="demo",title="周日计划" if cn else "Sunday plans",source="",updated=1780315200,
               pinned=True,rev=1,preference="quality")
    memory=dict(id="1",source="inferred",category="inference",origin="edited",state="active",
                text="可能喜欢安静的阅读空间。" if cn else "May prefer quiet places to read.",updated=1780315200)
    def handle(route):
        req=route.request
        def read(file):
            if before:
                return subprocess.check_output(["git","show",BEFORE+":"+str(file)],cwd=ROOT)
            return (ROOT/file).read_bytes()
        requests.append(req.url.split(".invalid")[-1])
        path=dispatch(route,"https://fixture.invalid", "zh-Hans" if cn else "",read=read)
        if path is None:
            return
        if path=="/challenge":
            return route.fulfill(json={"nonce":"fixture"})
        body=req.post_data_json
        if path in ("/resume","/pair"):
            return route.fulfill(json=grant)
        if path=="/history":
            if body["op"]=="list":
                return route.fulfill(json=dict(items=[row,dict(row,id="long",pinned=False,title="山谷 Valley "*25)]))
            assert body["op"]=="read"
            return route.fulfill(json=dict(row,turns=[turn(1)]))
        if path=="/memory":
            assert body["op"]=="list"
            return route.fulfill(json=dict(rows=[memory,dict(memory,id="2",text="茶"*160,source="confirmed",category="preference")],
                                          usage=dict(count=2,used=530,limit=500,budget=65536),rev=1,writable=True))
        raise AssertionError(path)

    def shot(name):
        if screenshots:
            page.screenshot(path=screenshots/f"{locale}-{'before' if before else 'desktop' if desktop else 'after'}-{name}.png")
    def fits(selector):
        assert page.eval_on_selector(selector,"e=>e.scrollWidth<=e.clientWidth+1"), selector

    page.route("**/*", handle)
    start=time.perf_counter()
    page.goto("https://fixture.invalid/")
    page.wait_for_selector("#pair")
    stats={"language":locale, "interactive_ms":round((time.perf_counter()-start)*1000),
           "load_ms":page.evaluate("Math.round(performance.getEntriesByType('navigation')[0].duration)")}
    if not before:
        notice=page.locator("#pairing #licensing")
        notice.locator("summary").click()
        assert notice.locator("pre").is_visible()
        assert notice.locator("pre").text_content()==(ROOT/"LICENSE").read_text()+"\n"+(ROOT/"THIRD_PARTY_NOTICES.md").read_text()
        notice.locator("summary").click()
    page.fill("#code","0123456789")
    page.click("#pair button")
    page.wait_for_selector("#chat")
    page.click("#historyButton")
    start=time.perf_counter()
    page.wait_for_selector(".openChat")
    stats["list_ms"]=round((time.perf_counter()-start)*1000)
    page.locator(".openChat").first.click()
    page.wait_for_selector("#log h3")
    shot("chat")
    if before:
        page.close()
        return
    assert page.locator("#settings #licensing").count()==1
    assert page.is_hidden("#update")
    assert page.locator('link[rel=manifest]').get_attribute("href")=="/app.webmanifest"
    assert page.evaluate("!navigator.serviceWorker.controller")
    if desktop:
        page.keyboard.press("Control+k")
        assert page.evaluate("document.activeElement.id==='find'")
        page.keyboard.press("Escape")
        page.keyboard.press("Alt+/")
        assert page.evaluate("document.activeElement.id==='question'")
        page.keyboard.press("Control+,")
        page.wait_for_selector("#settings")
        assert "Notebook" in page.inner_text("#device")
    else:
        page.click("#settingsButton")
    page.select_option("#theme","dark")
    page.click("#memoryButton")
    start=time.perf_counter()
    page.wait_for_selector("#memoryRows article")
    stats["memory_ms"]=round((time.perf_counter()-start)*1000)
    fits("#memoryPanel")
    page.locator("#memoryRows article").first.locator("button").first.click()
    page.wait_for_selector("#memoryEdit")
    shot("review")
    assert page.evaluate("el('memoryEdit').querySelector('button').getBoundingClientRect().height>=44")
    if desktop:
        assert not errors,errors
        page.close()
        return
    page.click("#memoryClose")
    page.click("#settingsButton")
    page.select_option("#size","largest")
    page.click("#closeSettings")
    page.emulate_media(reduced_motion="reduce",contrast="more")
    page.fill("#question","第一行\nSecond line\n第三行")
    page.evaluate("""()=>{
      question.dispatchEvent(new CompositionEvent('compositionstart'));
      question.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,isComposing:true}));
      el('chat').requestSubmit();
      question.dispatchEvent(new CompositionEvent('compositionend'));
    }""")
    for w,h in ((320,568),(430,932),(844,390),(390,844)):
        page.set_viewport_size(dict(width=w,height=h))
        page.wait_for_function("Math.abs(document.body.clientHeight-visualViewport.height)<2")
        assert page.input_value("#question").endswith("第三行")
        fits("body")
        fits("main")
        assert page.locator("#chat button").bounding_box()["height"]>=44
        assert page.evaluate("el('chat').getBoundingClientRect().bottom<=visualViewport.height+1")
    page.click("#historyButton")
    page.wait_for_selector(".openChat")
    fits("#drawer")
    page.click("#closeDrawer")
    stats.update(page.evaluate("""turn=>{
      clearTimeout(timer);
      const start=performance.now();
      timeline=Array.from({length:32},(_,seq)=>({...turn,seq}));
      timeline[0].answer='|'+('label|'.repeat(25))+'\\n```py\\n'+'a'.repeat(800)+'\\n```\\nhttps://example.invalid/'+'a'.repeat(800);
      timeline.at(-1).status='generating';
      renderTimeline(true);
      main.scrollTop=300;
      const top=main.scrollTop, first=el('turn-0'), loaded=performance.now();
      for(let n=0;n<50;n++){timeline.at(-1).answer+=' 字';renderTimeline()}
      if(main.scrollTop!==top||el('turn-0')!==first)throw Error('reader moved');
      return {page32_ms:Math.round(loaded-start),stream50_ms:Math.round(performance.now()-loaded),
              heap_bytes:performance.memory?.usedJSHeapSize??null};
    }""",turn(1)))
    fits("main")
    page.context.set_offline(True)
    page.wait_for_function("!navigator.onLine")
    assert ("离线" if cn else "Offline") in page.inner_text("#status")
    start=time.perf_counter()
    page.context.set_offline(False)
    page.wait_for_function("el('status').textContent.includes('Mac') && navigator.onLine && !checking")
    stats.update(reconnect_ms=round((time.perf_counter()-start)*1000),requests=len(requests))
    assert not errors,errors
    assert "/software" not in requests
    print(json.dumps(stats),flush=True)
    page.close()


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--engine",choices=["chromium","webkit"],default="chromium")
    args.add_argument("--executable")
    args.add_argument("--screens",type=Path)
    options=args.parse_args()
    if options.screens:
        options.screens.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=getattr(pw,options.engine).launch(executable_path=options.executable)
        for language in (False,True):
            if options.screens:
                exercise(browser,language,options.screens,True)
            exercise(browser,language,options.screens)
            exercise(browser,language,options.screens,desktop=True)
        browser.close()

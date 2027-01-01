"""Run the standalone probe on isolated origins. No server or real profiles."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

ORIGIN = 'https://probe.invalid/'
HTML = Path(__file__).with_name('pairing-probe.html')


def probe(engine, settings, profile, persistent, execution, record):
    browser = None

    def open_context():
        nonlocal browser
        if persistent:
            return engine.launch_persistent_context(profile, **settings)
        browser = engine.launch(**settings)
        return browser.new_context()

    def page_for(context):
        page = context.new_page()
        page.set_default_timeout(16000)
        def offline(route):
            if route.request.url == ORIGIN:
                return route.fulfill(path=HTML)
            # WebKit may route the probe's in-process Blob worker as a load.
            if route.request.url.startswith("blob:"+ORIGIN):
                return route.continue_()
            route.abort()
        page.route('**/*', offline)
        page.goto(ORIGIN)
        return page

    def run(page, mode):
        print('Checking', mode, flush=True)
        page.select_option('#execution', execution)
        page.click('#'+mode)
        seen = 0
        for _ in range(150):
            try:
                steps = page.inner_text('#steps').splitlines()
            except BrowserTimeout:
                print('page-observer-timeout', flush=True)
                return False
            for step in steps[seen:]:
                print(step, flush=True)
            seen = len(steps)
            if steps and steps[-1] in ('fail','pass','timeout','empty'):
                return steps[-1] == 'pass'
            page.wait_for_timeout(100)
        return False

    context = open_context()
    page = page_for(context)
    result = run(page, record)
    if result:
        page.reload()
        result = run(page, 'read')
    if persistent and result:
        context.close()
        context = open_context()
        print('Fresh process', flush=True)
        result = run(page_for(context), 'read')
    context.close()
    if browser:
        browser.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=['chromium','webkit'], default='webkit')
    parser.add_argument('--executable')
    parser.add_argument('--case', nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.case:
        store, execution, record = args.case
        with tempfile.TemporaryDirectory() as profile, sync_playwright() as pw:
            ok = probe(getattr(pw,args.engine), dict(executable_path=args.executable),
                       profile, store=='persistent', execution, record)
        return 0 if ok else 1
    failures = 0
    for store in ('ephemeral','persistent'):
        for execution,record in (('page','original'),('worker','original'),('worker','point')):
            print(args.engine,store,execution,record,flush=True)
            # A separate OS process can still observe a synchronous page hang.
            try:
                test = subprocess.run([sys.executable,'-B',__file__,*sys.argv[1:],
                                       '--case',store,execution,record],
                                      timeout=45, stderr=subprocess.DEVNULL)
                result = 'pass' if test.returncode == 0 else 'failed'
            except subprocess.TimeoutExpired:
                result = 'external-timeout'
            print('Outcome',result,flush=True)
            failures += result != 'pass'
    return int(bool(failures))


if __name__=='__main__':
    sys.exit(main())

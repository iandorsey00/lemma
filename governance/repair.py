"""One-time, owner-operated local 0.7.3 bridge repair. No launchd or trust edits."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from governance import supervised as signed
from governance.supervised import require
import web_release as web

OLD, NEW = "v0.7.3", "v0.7.4"
SHA = signed.RELEASES[NEW][0]


def private(path):
    info = path.lstat()
    require(path.resolve(strict=True) == path and path.is_dir() and
            info.st_uid == os.getuid() and not info.st_mode & 0o077)


def idle(data):
    private(data)
    private(data/"app")
    require(not os.path.lexists(data/"interrupted-job"))
    jobs = data/"jobs"
    require(not os.path.lexists(jobs) or
            (not jobs.is_symlink() and jobs.is_dir() and not any(jobs.iterdir())))


def check_pair(old, new):
    private(old)
    private(new)
    require((old/"VERSION").read_text().strip() == OLD and
            (new/"VERSION").read_text().strip() == NEW and (new/"COMMIT").read_text() == SHA)
    require((old/"release.pub").read_bytes() == (new/"release.pub").read_bytes())
    return web.digest(old), web.digest(new)


def stage(oid):
    data = web.DATA
    idle(data)
    require(web.installed(data) == OLD and re.fullmatch('[0-9a-f]{40}', oid))
    dest = data/"repair-074"
    require(not os.path.lexists(dest) and shutil.disk_usage(data).free >= 2*1024**3)
    pin = data/"app/release.pub"
    require(pin.is_file() and not pin.is_symlink())
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        work = Path(tmp)
        src = work/"src"
        src.mkdir()
        signed.git(src, "init", "-q")
        signed.git(src, "fetch", "--depth=1", "--no-tags", signed.REMOTE, "refs/tags/"+NEW)
        require(signed.git(src, "rev-parse", "FETCH_HEAD").decode().strip() == oid)
        signed.verify(src, NEW, oid, pin)
        signed.git(src, "checkout", "--detach", SHA)
        info = web.metadata(src, NEW, SHA)
        candidate = web.build(work, info, lambda phase: print(phase, flush=True))
        digests = check_pair(data/"app", candidate)
        dest.mkdir(mode=0o700)
        candidate.rename(dest/"app")
        return digests


def exchange(operation, digests):
    data = web.DATA
    idle(data)
    private(data/"repair-074")
    app, slot = data/"app", data/"repair-074/app"
    require(operation in ("activate", "restore"))
    old, new = (app, slot) if operation == "activate" else (slot, app)
    require(check_pair(old, new) == tuple(digests))
    web.exchange(slot)


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="operation", required=True)
    actions.add_parser("check").add_argument("since", type=float)
    actions.add_parser("stage").add_argument("oid")
    for op in ("activate", "restore"):
        actions.add_parser(op).add_argument("digests", nargs=2)
    args = parser.parse_args()
    require(sys.platform == "darwin" and os.getuid() != 0 and sys.stdin.isatty())
    os.umask(0o077)
    private(web.DATA)
    if args.operation == "check":
        require(0 < args.since <= time.time())
        previous = 0
        pid = None
        for _ in range(3):
            deadline = time.monotonic()+45
            while True:
                mark = web.read(web.DATA/"health")
                if web.healthy(NEW, args.since) and mark.get("time", 0) > previous:
                    break
                require(time.monotonic() < deadline)
                time.sleep(1)
            current = int((web.DATA/"ready").read_text())
            listing = subprocess.check_output(["/bin/launchctl","list"], text=True)
            require([r.split()[0] for r in listing.splitlines() if r.split()
                     and r.split()[-1] == "local.intelligence.remote"] == [str(current)])
            require(mark["pid"] == current and pid in (None, current) and web.installed(web.DATA) == NEW)
            pid, previous = current, mark["time"]
            print("Fresh 0.7.4 heartbeat from restarted worker", flush=True)
        return
    with web.lock(web.DATA/".update-lock"):
        if args.operation == "stage":
            print("Record independently, old then new:", *stage(args.oid))
            return
        require(input("Only with owner approval, type "+args.operation+" "+NEW+"\n") ==
                args.operation+" "+NEW)
        domain = "gui/"+str(os.getuid())
        ctl = ["/bin/launchctl", "print"]
        def status(name):
            return subprocess.run(ctl+[name], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode
        # Require an accessible GUI domain and the specific service-not-found status.
        require(status(domain) == 0 and status(domain+"/local.intelligence.remote") == 113)
        require(not os.path.lexists(web.DATA/"ready"))
        exchange(args.operation, args.digests)
        print("Code exchanged. Restart and verify independently.")


if __name__ == "__main__":
    main()

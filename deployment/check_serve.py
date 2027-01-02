"""Studio only. Observe an existing private route. Never run Serve or touch live health."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def listener():
    output = subprocess.check_output(["/bin/launchctl","list"], text=True)
    pid, = [row.split()[0] for row in output.splitlines()
            if row.split() and row.split()[-1] == "local.intelligence.remote"]
    if not pid.isdecimal() or int(pid) <= 1:
        raise ValueError()
    sockets = subprocess.check_output(["/usr/sbin/lsof","-nP","-a","-p",pid,
                                      "-iTCP","-sTCP:LISTEN","-Fn"], text=True)
    address, = [row for row in sockets.splitlines() if row.startswith("n")]
    port = int(re.fullmatch(r"n127\.0\.0\.1:([0-9]+)", address)[1])
    return pid, port


def observe(app, version, ts):
    if Path(app) != Path.home()/"source" or Path.home() != Path.cwd():
        raise ValueError()
    sys.path.insert(0, app)
    import remote_service as worker
    import web_release as web
    if worker.ROOT != Path(app) or web.ROOT != Path(app):
        raise ValueError()
    # Imports use a new HOME. Make health destination explicit as well.
    worker.DATA = web.DATA = Path.home()/"observations"
    worker.DATA.mkdir(mode=0o700)
    pid, port = listener()
    info = worker.query(ts, "status")
    login, origin = worker.server_identity(info)
    binding = dict(ts=ts, login=login, origin=origin, node=info["Self"]["ID"])
    started = time.time()
    previous = 0
    for i in range(3):
        if i:
            time.sleep(20)
        if listener() != (pid, port) or not worker.heartbeat(binding, port, version, started):
            raise ValueError()
        mark = web.read(worker.DATA/"health")
        if not (web.healthy(version, started) and mark["pid"] == os.getpid()
                and mark["time"] > previous and mark["started"] == started):
            raise ValueError()
        previous = mark["time"]
        print(version, "isolated observation", i+1, "passed", flush=True)
    if worker.private_route(worker.query(ts,"serve","status"), origin, "8443", port+1):
        raise ValueError()


def main():
    if sys.platform != "darwin" or os.getuid() == 0:
        sys.exit("Studio user session required")
    if len(sys.argv) == 4:
        observe(*sys.argv[1:])
        return
    if len(sys.argv) != 1:
        raise ValueError()
    sys.path.insert(0, str(ROOT))
    from governance.supervised import RELEASES
    ts = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    for version, (sha, *_) in RELEASES.items():
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            src = home/"source"
            src.mkdir()
            archive = subprocess.check_output(["git","--no-replace-objects","archive",sha], cwd=ROOT)
            subprocess.run(["/usr/bin/tar","-xf","-","-C",src], input=archive, check=True)
            subprocess.run([sys.executable,"-IB",Path(__file__).resolve(),src,version,ts],
                           env=dict(HOME=str(home),TMPDIR=str(home),PATH="/usr/bin:/bin:/usr/sbin:/sbin"),
                           cwd=home, check=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("STOP. Check local worker, listener and private Serve scope. No configuration printed.")

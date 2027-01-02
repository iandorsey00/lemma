"""User LaunchAgent and local-only pairing controls for Lemma."""
import base64
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from remote_chat import Server, server_identity, assistant, local_chat
from trusted import Registry, Trusted, TrustedHandler, active_devices

HOME = Path.home()
DATA = HOME / "Library/Application Support/Lemma/Remote"
LABEL = "local.intelligence.remote"
PLIST = HOME / "Library/LaunchAgents" / (LABEL + ".plist")
DOMAIN = "gui/" + str(os.getuid())
JOB = DOMAIN + "/" + LABEL
DB = Registry(DATA)
FLAG = DATA / "ready"



def home_assets():
    # Bundle the public, generic 180px mark in a worker module. Historical
    # signed packagers have a fixed asset list. Never serve private icons here.
    icon = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAALQAAAC0CAMAAAAKE/YAAAAAGFBMVEUVWE1JhXiQrqSUx7j19etqoZNFe2+x6dae"
        "6b27AAACLUlEQVR42u3b0XLCIBRFUQmB+/9/3HHq1BgTlHA5hrr3u+2SQYOQXC5ERERERERERERERETOhaD9d1Oc"
        "36zwV1ISkrO9Ky6jY9SZUwW5iDY7qbmAzmZZZM515gI6makmdc18LqPNVPOjdqD30eGK1syPyhldQMcrWvP98fb3"
        "8yt0NpMNda15Fx1/0ZKh9kIHu6W4lHuh7S/FUL96A++9NN7Rwmt5GzrZIuWyqQH9YBarj6JXZq36GDpHeyqqVk4H"
        "0ck2kw32AXSKtlMUsavRyYpJ2FXosD/Iy+HufoH8/+hrZbdmVh/4IIb9D6JoE+RbvvKubV1cVOSvuoxfxlwwjbk0"
        "HfNHwJg/t+4TRDs52tDSLQQ39G0PQXsY0IpWbov5ocNHBroRLdzqdUQLN9X90MLjCz+08qDID608knNDSw8/vdDi"
        "Y2Yf9EcCDRr0CQINGvQJAg0a9AkCDRr0CXJDK9+zFzqMiJ7ur+6/UeaFXtwo3H+jzAs9D4he3t08jYJOI6KX9773"
        "30f1QT/c+z4K+uHe9/7nGT5oGxCd297yZ9A2IDq3veXPoB8HWnBG54BePTYzBHr9fJLgYLEdvX4QrP9VvB09zeOh"
        "n8yCq3greuMxsLOjw9aDjYJz5wZ03n7aTnD/x2F0nuZ5IHQOaSo88NrfXP/E3MuGgY6O7rX0AL2u13qpK7rX0gP0"
        "ul5LD9Dreq2XuqJ7LT1Ar+tkJiIiIiIiIiIiIiIiIiIiuvwAGXpJXiys9M8AAAAASUVORK5CYII="
    )
    manifest = dict(id="/", name="Lemma", short_name="Lemma", start_url="/", scope="/",
                    display="standalone", theme_color="#15584d", background_color="#fafaf7",
                    icons=[dict(src="/touch.png", sizes="180x180", type="image/png")])
    return {"/app.webmanifest": (json.dumps(manifest).encode(), "application/manifest+json"),
            "/touch.png": (icon, "image/png")}


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Ambiguous Tailscale status")
    return fields


def private_route(serve, origin, port, listener):
    """Require one complete private HTTPS binding. Never overlay sessions."""
    if (not isinstance(serve, dict) or port not in ("8443", "8444")
            or type(listener) is not int or not 1 <= listener <= 65535
            or not re.fullmatch(r"https://[a-z0-9-]+(?:\.[a-z0-9-]+)+\.ts\.net:" + port, origin)):
        return False
    host = origin[8:].rsplit(":", 1)[0]
    foreground = serve.get("Foreground", {})
    if not isinstance(foreground, dict) or not all(isinstance(k, str) and k.strip() for k in foreground):
        return False
    seen = set()
    for scope in [{k: v for k, v in serve.items() if k != "Foreground"}, *foreground.values()]:
        if not isinstance(scope, dict) or scope.keys() - {"TCP", "Web", "AllowFunnel"}:
            return False
        tcp, web, funnel = (scope.get(key, {}) for key in ("TCP", "Web", "AllowFunnel"))
        if not all(isinstance(item, dict) for item in (tcp, web, funnel)):
            return False
        # Preflight already prohibits Funnel. Fail closed on any active exposure.
        if any(value is not False or name not in web for name, value in funnel.items()):
            return False
        if set(tcp) - {"8443", "8444"} or seen.intersection(tcp):
            return False
        if set(web) != {host + ":" + p for p in tcp}:
            return False
        for p, mode in tcp.items():
            if not isinstance(mode, dict) or set(mode) != {"HTTPS"} or mode["HTTPS"] is not True:
                return False
            entry = web[host + ":" + p]
            if not isinstance(entry, dict) or set(entry) != {"Handlers"}:
                return False
            handlers = entry["Handlers"]
            if not isinstance(handlers, dict) or set(handlers) != {"/"}:
                return False
            root = handlers["/"]
            if not isinstance(root, dict) or set(root) != {"Proxy"}:
                return False
            proxy = root["Proxy"]
            match = isinstance(proxy, str) and re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", proxy)
            if not match or int(match[1]) > 65535 or (p == port) != (int(match[1]) == listener):
                return False
        seen.update(tcp)
    return port in seen


def heartbeat(config, listener, version, started):
    import web_release
    info = query(config["ts"], "status")
    expected = config.get("host", config["login"]), config["origin"].rsplit(":", 1)[0]+":8443"
    if server_identity(info) != expected or info["Self"]["ID"] != config["node"]:
        return False
    serve = query(config["ts"], "serve", "status")
    if private_route(serve, config["origin"], config.get("port", "8443"), listener):
        web_release.write(DATA / "health", dict(version=version, started=started,
                                              time=time.time(), pid=os.getpid()))
    # Local readiness is independent of verified update health.
    return True


def query(ts, *args):
    return json.loads(subprocess.check_output([ts,*args,"--json"], timeout=10,
                                              stderr=subprocess.DEVNULL), object_pairs_hook=unique_fields)


def secondary():
    path = DATA / "secondary.json"
    if not os.path.lexists(path):
        return None
    info = path.lstat()
    if (path.is_symlink() or not path.is_file() or info.st_uid != os.getuid()
            or info.st_nlink != 1 or info.st_mode & 0o077):
        raise ValueError("Unsafe guest settings")
    cfg = json.loads(path.read_text())
    if set(cfg) != {"host", "guest"} or cfg["host"] == cfg["guest"]:
        raise ValueError("Distinct logins required")
    for value in cfg.values():
        if not value.isascii() or not value.isprintable() or "@" not in value or " " in value:
            raise ValueError("Expected a login email")
    return cfg


def preflight(ts=None):
    ts = ts or shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    info = query(ts, "status")
    login, origin = server_identity(info)
    config = query(ts, "serve", "status") or {}
    other = secondary()
    port = "8444" if other else "8443"
    if other and other["host"] != login:
        sys.exit("Wrong Mac Tailscale identity. Do not switch the host login.")
    if config.get("AllowFunnel") or port in (config.get("TCP") or {}):
        sys.exit("Stop Phase 6A with Control-C first. Check for other Serve or Funnel settings.")
    if other:
        return dict(ts=ts, login=other["guest"], origin=origin.rsplit(":",1)[0]+":8444",
                    node=info["Self"]["ID"], host=login, port="8444")
    return dict(ts=ts, login=login, origin=origin, node=info["Self"]["ID"])


def run():
    started = time.time()
    FLAG.unlink(missing_ok=True)
    with DB.locked() as state:
        config = state["binding"]
    if config != preflight(config["ts"]):
        sys.exit("Tailscale binding changed.")
    session = Trusted(config["login"], config["origin"], assistant("personal").name,
                      local_chat("personal"), DB)
    from identity import personal_logo
    session.logo = personal_logo(HOME/".config/local-intelligence")
    import web_release
    original = web_release.installed(DATA)
    with Server(session, TrustedHandler, "trusted_phone") as server:
        if assistant("personal").language == "zh-Hans":
            server.assets["/"] = ((ROOT/"trusted_phone/zh-Hans/index.html").read_bytes(), "text/html")
        server.assets.update(home_assets())
        server.timeout = 0.5
        for sig in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP):
            signal.signal(sig, lambda *_: session.ended.set())
        child = subprocess.Popen([config["ts"],"serve","--https="+config.get("port","8443"),
                                  f"http://127.0.0.1:{server.server_port}"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            check_at = time.monotonic()+2
            while not session.ended.is_set() and child.poll() is None:
                if not session.busy.locked() and web_release.installed(DATA) != original:
                    # launchd KeepAlive restarts the service on the new code.
                    time.sleep(1)
                    break
                if time.monotonic() >= check_at:
                    if not heartbeat(config, server.server_port, original, started):
                        break
                    FLAG.write_text(str(os.getpid()))
                    check_at = time.monotonic()+20
                server.handle_request()
        finally:
            session.ended.set()
            FLAG.unlink(missing_ok=True)
            if child.poll() is None:
                child.send_signal(signal.SIGINT)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.terminate()


def ctl(*args):
    return subprocess.run(["/bin/launchctl",*args],check=True,stdout=subprocess.DEVNULL)


def running():
    try:
        if abs(time.time()-FLAG.stat().st_mtime)>45:
            return False
        os.kill(int(FLAG.read_text()),0)
        return True
    except (OSError,ValueError):
        return False


def plist():
    return dict(Label=LABEL, ProgramArguments=[sys.executable,"-IB",str(ROOT/"remote_service.py"),"run"],
                EnvironmentVariables=dict(HOME=str(HOME),PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"),
                RunAtLoad=True,KeepAlive=True,ThrottleInterval=20,Umask=0o077,
                StandardOutPath="/dev/null",StandardErrorPath="/dev/null")


def install():
    if ROOT != DATA / "app" or os.path.lexists(PLIST):
        sys.exit("Expected a new, private Remote/app installation.")
    binding = preflight()
    with DB.locked(True) as state:
        if state.get("binding",binding)!=binding:
            sys.exit("Refusing to switch Tailscale identities.")
        state["binding"]=binding
    PLIST.parent.mkdir(exist_ok=True)
    with PLIST.open("xb") as f:
        plistlib.dump(plist(), f)
    try:
        ctl("bootstrap",DOMAIN,str(PLIST))
    except Exception:
        PLIST.unlink()
        raise
    for _ in range(35):
        if running():
            return
        time.sleep(1)
    sys.exit("Agent installed but not ready. Check Tailscale and macOS Login Items, then run status.")


def recovery_agent():
    label = LABEL + ".recovery"
    target = DATA / "Recovery"
    plist_path = PLIST.with_name(label + ".plist")
    if not plist_path.exists():
        if ROOT != DATA / "app":
            raise ValueError("Use the installed service")
        (DATA / "jobs").mkdir(mode=0o700, exist_ok=True)
        (target / "scripts").mkdir(mode=0o700, parents=True, exist_ok=True)
        for relative in ("web_release.py", "scripts/updater.py"):
            shutil.copyfile(ROOT / relative, target / relative)
        agent = plist()
        agent.pop("KeepAlive")
        agent.pop("RunAtLoad")
        agent.update(Label=label, QueueDirectories=[str(DATA / "jobs")],
                     ProgramArguments=[sys.executable, "-IB", str(target / "web_release.py"), "supervise"])
        with plist_path.open("xb") as out:
            plistlib.dump(agent, out)
    try:
        ctl("print", DOMAIN + "/" + label)
    except subprocess.CalledProcessError:
        ctl("bootstrap", DOMAIN, str(plist_path))


def refresh_recovery():
    """Explicit local upgrade only. Keep the existing agent and pinned updater."""
    import tempfile
    import web_release
    target = DATA/"Recovery/web_release.py"
    if ROOT != DATA/"app" or not target.is_file() or target.is_symlink():
        raise ValueError("Expected installed worker and recovery supervisor")
    with web_release.lock(DATA/".update-lock"):
        if (web_release.JOB.exists() or (DATA/"interrupted-job").exists()
                or (target.parent/"scripts/updater.py").read_bytes() != (ROOT/"scripts/updater.py").read_bytes()):
            raise ValueError("Check pending updates and compatibility")
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as staged:
            staged.write((ROOT/"web_release.py").read_bytes())
            staged.flush()
            os.fsync(staged.fileno())
        os.replace(staged.name,target)


def only_device(state):
    active = active_devices(state)
    if len(active) != 1:
        raise ValueError("Select a device in Remote access on the Mac")
    return active[0]


def update_permission(limit):
    with DB.locked() as state:
        generation = only_device(state)["generation"]
    if limit != "off":
        recovery_agent()
    with DB.locked(True) as state:
        device = only_device(state)
        if device["generation"] != generation or device["until"] <= time.time():
            raise ValueError("Pairing changed")
        if limit == "off":
            device.pop("updates", None)
        else:
            import secrets
            device["updates"] = dict(limit=limit, channel="stable", revision=secrets.token_hex(16))
    print("Browser software update permission:", limit)


def main(command):
    os.umask(0o077)
    if command=="refresh-recovery":
        return refresh_recovery()
    if command=="self-test":
        for asset in ("index.html","zh-Hans/index.html","app.js","style.css"):
            if not (ROOT/"trusted_phone"/asset).read_bytes():
                raise ValueError("Missing asset")
        return
    if command in ("updates-stable", "updates-rc", "updates-dev", "updates-off"):
        return update_permission(command.split("-")[1])
    if command=="run":
        return run()
    if command=="preflight":
        preflight()
        print("Tailscale identity and available port checked.")
        return
    if command=="check-chat":
        reply=local_chat("personal").handle({"action":"chat","text":"Reply with the word Ready."})
        if not reply["answer"].strip():
            sys.exit("Check local Ollama.")
        print("Local 27B chat replied.")
        return
    if command=="install":
        install()
        command="pair"
    if command == "access":
        from chat_contract import CAPABILITIES
        with DB.locked() as state:
            device = only_device(state)
            if device.get("until", 0) <= time.time():
                sys.exit("Pair a browser first.")
            generation = device["generation"]
            print("Current access:", ", ".join(device.get("access", [])) or "off")
        print("Replace paired browser access. Enter space-separated sources or off:")
        print(" ".join(CAPABILITIES))
        modes = input().split()
        if not modes or (modes != ["off"] and not set(modes) <= set(CAPABILITIES)):
            sys.exit("Invalid sources. Access unchanged.")
        DB.set_access(generation, [] if modes == ["off"] else modes)
        print("Access updated. Reload Safari.")
        return
    if command=="revoke":
        DB.revoke()
        print("All browser access revoked. Pending codes cancelled.")
    elif command=="stop":
        DB.revoke()
        ctl("bootout",JOB)
        PLIST.unlink()
        print("Browser revoked and login agent removed. Private app copy retained.")
    elif command=="start":
        install()
        print("Started. Use pair to authorize a browser.")
    elif command in ("status","pair"):
        with DB.locked() as state:
            host=state["binding"]["origin"]
            count=len(active_devices(state))
        print("Agent:", "running" if running() else "not ready")
        print("Active paired devices:",count)
        if command=="pair":
            if not running():
                sys.exit("Wait for the Mac agent and Tailscale, then retry.")
            print("Keep this output private. New browsers start with chat only.")
            print("Open in regular Safari:",host)
            print("One-time code (5 minutes):",DB.invite())
    else:
        sys.exit("Use status, pair, access, revoke, stop or start.")


if __name__=="__main__":
    try:
        main(sys.argv[1] if len(sys.argv)==2 else "")
    except (OSError,KeyError,ValueError,subprocess.SubprocessError):
        sys.exit("Remote service unavailable. Check Tailscale, the agent and local permissions.")

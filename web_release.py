"""Per-account code updates. Pairing state and preferences live outside app/."""
from contextlib import contextmanager
import ctypes
import datetime
import fcntl
import hashlib
import json
import platform
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import secrets

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from scripts import updater

DATA = Path.home() / "Library/Application Support/Lemma/Remote"
ASSETS = ("LICENSE", "THIRD_PARTY_NOTICES.md", "scripts/updater.py", "personality.md", "trusted_phone/index.html",
          "trusted_phone/zh-Hans/index.html", "trusted_phone/app.js", "trusted_phone/style.css")


def source(repo, relative):
    path = repo / relative
    if (path.resolve() != repo.resolve() / relative or not path.is_file()
            or path.stat().st_size == 0):
        raise ValueError("Invalid release file")
    return path


def modules(repo):
    # Read only from the authenticated candidate checkout, never from the client.
    names = source(repo, "web_modules.txt").read_text(encoding="ascii").splitlines()
    if (not 1 <= len(names) <= 128 or len(set(names)) != len(names)
            or not {"remote_service", "trusted", "web_release"} <= set(names)
            or any(not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", name)
                   or name.startswith("test_") for name in names)):
        raise ValueError("Invalid worker manifest")
    return names


def release(repo):
    info = plistlib.loads((repo / "macOS/Info.plist").read_bytes())
    if info["CFBundleIdentifier"] != "local.intelligence.desktop":
        raise ValueError("Unexpected package.")
    tag = "v" + info["CFBundleShortVersionString"]
    updater.version(tag)
    return tag


def package(repo, dest, key, verifier):
    dest.mkdir(mode=0o700)
    files = [name + ".py" for name in modules(repo)]
    for relative in [*files, *ASSETS]:
        path = source(repo, relative)
        target = dest / relative
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        if target.suffix == ".py":
            compile(target.read_bytes(), relative, "exec")
    shutil.copyfile(key, dest/"release.pub")
    shutil.copyfile(verifier, dest/"verify-browser")
    (dest/"verify-browser").chmod(0o700)
    (dest/"VERSION").write_text(release(repo))


def installed(data):
    marker = data / "app/VERSION"
    tag = marker.read_text().strip() if marker.exists() else "v0.0.0"
    updater.web_version(tag)
    return tag


def swap(data, candidate, expected, authorized):
    # Temporary and backup paths stay on the same volume as the running copy.
    fd = os.open(data/".update-lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        info = data.lstat()
        app = data/"app"
        if (data.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077 or app.is_symlink()
                or installed(data) != expected or not authorized()):
            raise PermissionError("Instance changed. Check again.")
        backup = Path(tempfile.mkdtemp(prefix="previous-",dir=data))/"app"
        app.rename(backup)
        try:
            candidate.rename(app)
        except BaseException:
            backup.rename(app)
            raise
    finally:
        os.close(fd)


# The recovery agent runs a private copy of this module outside the replaceable app.
# launchd starts it only while the per-account jobs directory is nonempty.
JOB = DATA / "jobs/current"
STATE = DATA / "release-state"
HEALTH_TIMEOUT = 120
TARGET = "web"


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def write(path, value):
    with tempfile.NamedTemporaryFile("w", dir=DATA, delete=False) as out:
        json.dump(value, out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


@contextmanager
def lock(path):
    fd = os.open(path, os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def metadata(repo, tag, commit):
    updater.web_version(tag)
    path = source(repo, "release-manifest.txt")
    if path.stat().st_size > 16384:
        raise ValueError("Oversized manifest")
    info = json.loads(path.read_text())
    if (set(info) != {"version", "en", "zh", "schema", "components"}
            or info["version"] != tag or tag.partition("-")[0] != release(repo)
            or info["schema"] != 1 or info["components"] != ["web", "worker"]
            or not all(isinstance(info[k], str) and 0 < len(info[k].strip()) <= 2000
                       for k in ("en", "zh"))):
        raise ValueError("Incompatible release")
    return dict(info, commit=commit)


def checkout(work, tag, progress):
    updater.web_version(tag)
    repo = work / "src"
    updater.run(updater.GIT, "init", "-q", repo, cwd=work)
    updater.run(updater.GIT, "fetch", "--depth=1", "--no-tags", updater.REMOTE,
                "refs/tags/" + tag, cwd=repo, timeout=120)
    progress("verifying")
    raw = updater.run(updater.GIT, "cat-file", "tag", "FETCH_HEAD", cwd=repo)
    commit = updater.authenticate(raw, tag, DATA / "app/release.pub", work, web=True)
    updater.run(updater.GIT, "checkout", "--detach", commit, cwd=repo)
    timestamp = int(raw.splitlines()[3].rsplit(b" ", 2)[-2])
    date = datetime.datetime.fromtimestamp(timestamp, datetime.timezone.utc).date()
    return dict(metadata(repo, tag, commit), date=date.isoformat())


def build(work, info, progress):
    repo = work / "src"
    env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=str(work), TMPDIR=str(work))

    def run(args, cwd=repo):
        subprocess.run(args, env=env, cwd=cwd, timeout=600, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    progress("building")
    run(["/usr/bin/xcrun", "swiftc", "-swift-version", "5", "-module-cache-path",
         str(work / "cache"), "scripts/VerifyBrowser.swift", "-o", "verify-browser"])
    progress("testing")
    run([sys.executable, "-B", "-m", "unittest"])
    candidate = work / "candidate"
    package(repo, candidate, DATA / "app/release.pub", repo / "verify-browser")
    (candidate / "VERSION").write_text(info["version"])
    (candidate / "COMMIT").write_text(info["commit"])
    run([sys.executable, "-IB", "remote_service.py", "self-test"], candidate)
    return candidate


def digest(folder):
    result = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            raise ValueError("Unexpected link")
        if path.is_file():
            result.update(str(path.relative_to(folder)).encode() + b"\0")
            result.update(hashlib.sha256(path.read_bytes()).digest())
    return result.hexdigest()


def slot(name):
    if not re.fullmatch("previous-[a-z0-9_]+", name):
        raise ValueError("Invalid backup")
    return DATA / name / "app"


def exchange(backup):
    # Single filesystem operation. Even a killed supervisor leaves both trees intact.
    libc = ctypes.CDLL(None, use_errno=True)
    live, other = os.fsencode(DATA / "app"), os.fsencode(backup)
    if sys.platform == "darwin":
        result = libc.renamex_np(live, other, 2)  # RENAME_SWAP
    else:
        result = libc.renameat2(-100, live, -100, other, 2)  # Linux RENAME_EXCHANGE
    if result:
        raise OSError(ctypes.get_errno(), "Cannot exchange installations")


def devices(state):
    """The original slot remains readable by the independently installed bridge."""
    records = ([state["browser"]] if "browser" in state else []) + state.get("devices", [])
    if (len(records) > 8 or any(len({d[field] for d in records}) != len(records)
                               for field in ("key", "generation"))):
        raise ValueError("Invalid pairing registry")
    return records


def device_for(state, generation):
    return next((d for d in devices(state) if d["generation"] == generation), {})


def grant(state, generation):
    device = device_for(state, generation)
    permission = device.get("updates")
    if (device.get("generation") != generation or device.get("until", 0) <= time.time()
            or not permission or permission["limit"] not in updater.CHANNELS):
        raise PermissionError("Update permission required")
    return permission


def channels(permission):
    return updater.CHANNELS[:updater.CHANNELS.index(permission["limit"]) + 1]


def desktop():
    path = Path.home() / "Applications/Lemma.app/Contents/Info.plist"
    try:
        info = plistlib.loads(path.read_bytes())
        if info["CFBundleIdentifier"] == "local.intelligence.desktop":
            return info["CFBundleShortVersionString"]
    except (OSError, KeyError, ValueError, plistlib.InvalidFileException):
        pass
    return None


def readiness(until):
    # Called only on the authenticated administration screen. No model requests.
    result = dict(pairingExpires=until, lowSpace=shutil.disk_usage(DATA).free < 2 * 1024**3)
    if sys.platform != "darwin" or ROOT != DATA / "app":
        return result
    import http.client
    from local_intelligence import CHAT_MODEL
    try:
        label = "gui/" + str(os.getuid()) + "/local.intelligence.remote.recovery"
        result["agent"] = (DATA / "Recovery/web_release.py").is_file() and subprocess.run(
            ["/bin/launchctl", "print", label], timeout=2,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        result["agent"] = False
    conn = http.client.HTTPConnection("127.0.0.1", 11434, timeout=1)
    try:
        conn.request("GET", "/api/tags")
        response = conn.getresponse()
        result["model"] = response.status == 200 and any(
            m["name"] == CHAT_MODEL for m in json.loads(response.read(262144))["models"])
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        result["model"] = False
    finally:
        conn.close()
    return result


def legacy_restore_issue(state, current, target):
    """Manual cross-version restores only. Never impede emergency recovery."""
    if not updater.web_version(target)[:3] < (0, 11, 0) <= updater.web_version(current)[:3]:
        return None
    # The bridge cannot revoke additional slots. Previously granted capabilities
    # can reappear on a subsequent upgrade. Keep only the primary update grant.
    primary = state.get("browser", {})
    if (not primary or state.get("devices") or state.get("invite", {}).get("until", 0) > time.time()
            or any(primary.get(k) for k in ("access", "memory", "history"))):
        return "devices"
    # A pre-0.11 supervisor cannot make the same check under the final lock.
    app, agent = DATA/"app/web_release.py", DATA/"Recovery/web_release.py"
    try:
        if (app.is_symlink() or agent.is_symlink() or not app.is_file()
                or not agent.is_file() or agent.read_bytes() != app.read_bytes()):
            return "supervisor"
    except OSError:
        return "supervisor"
    return None


def check_restore(state, current, target):
    if legacy_restore_issue(state, current, target):
        raise PermissionError("Prepare rollback on the Mac first")


def status(permission):
    saved = read(STATE)
    active = read(JOB)
    current = installed(DATA)
    previous = saved.get("previous", {})
    health = read(DATA / "health")
    if not active and saved.get("phase") == "checking":
        saved["phase"] = "idle"
    if previous and not updater.eligible(previous["version"], permission["channel"]):
        previous = {}
    if saved.get("phase") == "awaiting" and saved.get("expires", 0) < time.time():
        saved["phase"] = "idle"
    issue = legacy_restore_issue(read(DATA/"trust.json"), current, previous["version"]) if previous else None
    return dict(current=current, desktop=desktop(), channel=permission["channel"],
                channels=channels(permission), phase=active.get("phase", saved.get("phase", "idle")),
                busy=bool(active), target=active.get("release", {}).get("version"),
                last=saved.get("last"), health=health.get("time"), running=health.get("version"),
                failedAt=saved.get("failedAt"), backupAt=saved.get("backupAt"),
                ready=healthy(current, 0), blocked=(DATA / "interrupted-job").exists(),
                previous=None if issue else previous.get("version"), restoreIssue=issue, error=saved.get("error"))


class Offer:
    def __init__(self):
        self.pending = None

    def request(self, registry, generation, path, body):
        if registry.root != DATA:
            raise PermissionError("Wrong account")
        if type(body) is not dict:
            raise ValueError("Invalid request")
        with registry.locked() as state:
            permission = grant(state, generation)
        if path == "/software" and not body:
            return dict(status(permission), **readiness(device_for(state, generation)["until"]))
        with lock(DATA / ".update-lock"):
            if JOB.exists() or (DATA / "interrupted-job").exists():
                raise ValueError("Installation in progress")
            if path == "/cancel" and not body:
                self.pending = None
                write(STATE, dict(read(STATE), phase="idle"))
                return status(permission)
            if path == "/channel" and set(body) == {"channel"}:
                if body["channel"] not in channels(permission):
                    raise PermissionError("Channel unavailable")
                with registry.locked(True) as state:
                    current = grant(state, generation)
                    if current != permission:
                        raise PermissionError("Permission changed")
                    current.update(channel=body["channel"], revision=secrets.token_hex(16))
                self.pending = None
                write(STATE, dict(read(STATE), phase="idle"))
                return status(current)
            if path == "/install":
                return self.install(registry, generation, body)
            if body or path not in ("/updates", "/restore"):
                raise ValueError("Unknown operation")
            self.pending = None
            saved = read(STATE)
            saved.pop("error", None)
            write(STATE, dict(saved, phase="checking"))
            try:
                if path == "/restore":
                    with registry.locked() as state:
                        check_restore(state, installed(DATA), saved["previous"]["version"])
                return self.review(generation, permission, path == "/restore", saved)
            except Exception:
                write(STATE, dict(saved, phase="failed", error="checking"))
                raise

    def review(self, generation, permission, restore, saved):
        current = installed(DATA)
        if restore:
            previous = saved["previous"]
            if not updater.eligible(previous["version"], permission["channel"]):
                raise PermissionError("Ineligible rollback channel")
            if digest(slot(previous["slot"])) != previous["digest"]:
                raise ValueError("Backup changed")
            info = dict(version=previous["version"], commit=previous["digest"])
        else:
            refs = updater.run(updater.GIT, "ls-remote", "--tags", "--refs", updater.REMOTE,
                               cwd=DATA, timeout=25)
            latest = updater.latest_web(refs, current, permission["channel"])
            if latest == current:
                write(STATE, dict(saved, phase="current"))
                return status(permission)
            with tempfile.TemporaryDirectory(dir=DATA) as tmp:
                info = checkout(Path(tmp), latest, lambda phase: None)
        write(STATE, dict(saved, phase="available"))
        token = secrets.token_urlsafe(24)
        action = "restore" if restore else "install"
        confirmation = dict(confirm=info["version"], commit=info["commit"], target=TARGET,
                            action=action, token=token)
        job = dict(generation=generation, permission=permission, expected=current,
                   release=info, restore=restore, phase="downloading", created=time.time())
        self.pending = (time.monotonic() + 180, confirmation, job)
        write(STATE, dict(saved, phase="awaiting", expires=time.time() + 180))
        return dict(status(permission), release=info, confirmation=confirmation)

    def install(self, registry, generation, body):
        pending, self.pending = self.pending, None
        if not pending:
            raise ValueError("Check again")
        expires, confirmation, job = pending
        with registry.locked() as state:
            if (time.monotonic() >= expires or generation != job["generation"]
                    or body != confirmation or installed(DATA) != job["expected"]
                    or grant(state, generation) != job["permission"]):
                raise ValueError("Offer expired")
            if job["restore"]:
                check_restore(state, job["expected"], job["release"]["version"])
            write(JOB, job)
        return {"accepted": True}


def healthy(version, since):
    mark = read(DATA / "health")
    return (mark.get("version") == version and mark.get("started", 0) >= since
            and 0 <= time.time() - mark.get("time", 0) < 40)


def wait_for_health(version, since):
    deadline = time.monotonic() + HEALTH_TIMEOUT
    while time.monotonic() < deadline:
        if healthy(version, since):
            return True
        time.sleep(2)
    return False


def prepare(job, saved, progress):
    if job["restore"]:
        previous = saved["previous"]
        backup = slot(previous["slot"])
        if (previous["digest"] != job["release"]["commit"] or digest(backup) != previous["digest"]
                or (backup / "VERSION").read_text().strip() != job["release"]["version"]):
            raise ValueError("Backup changed")
        return backup
    if shutil.disk_usage(DATA).free < 2 * 1024**3:
        raise OSError("Insufficient disk space")
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        work = Path(tmp)
        info = checkout(work, job["release"]["version"], progress)
        if info != job["release"]:
            raise ValueError("Release changed")
        candidate = build(work, info, progress)
        backup = Path(tempfile.mkdtemp(prefix="previous-", dir=DATA)) / "app"
        candidate.rename(backup)
        return backup


def activate(job, saved, progress):
    if time.time() - job["created"] > 180:
        raise ValueError("Queued request expired")
    backup = prepare(job, saved, progress)
    progress("backing_up")
    job["backup"] = dict(slot=backup.parent.name, digest=digest(DATA / "app"),
                         version=job["expected"])
    # Serialize the final permission check and exchange with pairing and revocation.
    fd = os.open(DATA, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        state = read(DATA / "trust.json")
        permission = grant(state, job["generation"])
        if job["restore"]:
            check_restore(state, job["expected"], job["release"]["version"])
        if (permission != job["permission"] or installed(DATA) != job["expected"]
                or not healthy(job["expected"], 0)):
            raise PermissionError("Authorization or installation changed")
        job["since"] = time.time()
        progress("installing")
        exchange(backup)
    finally:
        os.close(fd)
    progress("restarting")


def recover(job, progress):
    backup = slot(job["backup"]["slot"])
    # VERSION may be missing or unreadable on a broken candidate. Identify
    # the known-good directory independently on either side of the exchange.
    if digest(backup) == job["backup"]["digest"]:
        job["since"] = time.time()
        progress("rolling_back")
        exchange(backup)
        # Only restart this account's web worker, including a hung candidate.
        if sys.platform == "darwin" and DATA == Path.home() / "Library/Application Support/Lemma/Remote":
            subprocess.run(["/bin/launchctl", "kickstart", "-k",
                            "gui/" + str(os.getuid()) + "/local.intelligence.remote"],
                           timeout=20, check=False)
    elif digest(DATA / "app") != job["backup"]["digest"]:
        return False
    return wait_for_health(job["expected"], job["since"])


def supervise():
    with lock(DATA / ".update-lock"):
        if not JOB.exists():
            return
        try:
            run_job()
        except Exception:
            # A malformed journal or failed rollback must not keep QueueDirectories hot.
            JOB.rename(DATA / "interrupted-job")
            write(STATE, dict(phase="failed", error="rolling_back", failedAt=time.time()))


def run_job():
    job = read(JOB)
    saved = read(STATE)

    def progress(phase):
        job["phase"] = phase
        write(JOB, job)

    try:
        if job["phase"] == "downloading":
            progress("fetching")
            activate(job, saved, progress)
        if job["phase"] not in ("installing", "restarting", "checking_health"):
            raise ValueError("Interrupted job")
        version = job["release"]["version"]
        if installed(DATA) != version:
            raise ValueError("Exchange interrupted")
        progress("checking_health")
        if not wait_for_health(version, job["since"]):
            raise TimeoutError("Worker not ready")
        saved.update(phase="restored" if job["restore"] else "completed",
                     last=time.time(), backupAt=job["since"], previous=job["backup"])
        saved.pop("error", None)
    except Exception:
        saved.update(phase="failed", failedAt=time.time(), error=job["phase"])
        if job["phase"] in ("installing", "restarting", "checking_health", "rolling_back"):
            if (job["phase"] != "installing"
                    or digest(slot(job["backup"]["slot"])) == job["backup"]["digest"]):
                if recover(job, progress):
                    saved["phase"] = "restored"
                else:
                    raise RuntimeError("Recovery unconfirmed")
    write(STATE, saved)
    JOB.unlink()


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["supervise"]:
        supervise()
    elif sys.argv[1:] == ["check"]:
        refs = updater.run(updater.GIT, "ls-remote", "--tags", "--refs", updater.REMOTE,
                           cwd=DATA, timeout=25)
        current = installed(DATA)
        latest = updater.latest_web(refs, current, "stable")
        print(latest if latest != current else "")
    elif len(sys.argv) == 3 and sys.argv[1] == "install":
        # Local stable-only control for accounts without the recovery agent.
        tag = sys.argv[2]
        current = installed(DATA)
        updater.version(tag)
        if (DATA / "jobs").exists() or updater.web_version(tag) <= updater.web_version(current):
            sys.exit(2)
        with tempfile.TemporaryDirectory(dir=DATA) as tmp:
            info = checkout(Path(tmp), tag, lambda phase: None)
            candidate = build(Path(tmp), info, lambda phase: None)
            swap(DATA, candidate, current, lambda: not (DATA / "jobs").exists())
    else:
        sys.exit(2)

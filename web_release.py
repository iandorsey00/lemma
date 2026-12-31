"""Per-account code updates. Pairing state and preferences live outside app/."""
import fcntl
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
ASSETS = ("scripts/updater.py", "personality.md", "trusted_phone/index.html",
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
    updater.version(tag)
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


def stage(tag, expected, authorized):
    if updater.version(tag) <= updater.version(expected):
        raise ValueError("Expected a newer release.")
    key = DATA/"app/release.pub"
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        work = Path(tmp)
        repo = work/"src"
        updater.run(updater.GIT, "init", "-q", repo, cwd=work)
        updater.run(updater.GIT, "fetch", "--depth=1", "--no-tags", updater.REMOTE,
                    "refs/tags/"+tag, cwd=repo, timeout=120)
        raw = updater.run(updater.GIT, "cat-file", "tag", "FETCH_HEAD", cwd=repo)
        commit = updater.authenticate(raw, tag, key, work)
        updater.run(updater.GIT,"checkout","--detach",commit,cwd=repo)
        if release(repo) != tag:
            raise ValueError("Release version mismatch.")
        env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin",HOME=tmp,TMPDIR=tmp)
        for args in (["/usr/bin/xcrun","swiftc","-swift-version","5","-module-cache-path",
                      str(work/"cache"),"scripts/VerifyBrowser.swift","-o","verify-browser"],
                     [sys.executable,"-B","-m","unittest"]):
            subprocess.run(args,env=env,cwd=repo,timeout=600,check=True,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        candidate = work/"candidate"
        package(repo,candidate,key,repo/"verify-browser")
        subprocess.run([sys.executable,"-IB",candidate/"remote_service.py","self-test"],
                       env=env,cwd=candidate,timeout=20,check=True)
        swap(DATA,candidate,expected,authorized)


class Offer:
    def __init__(self):
        self.pending = None

    def check(self, generation):
        self.pending = None
        current = installed(DATA)
        if not (DATA/"app/release.pub").is_file():
            raise ValueError("No release key.")
        refs = updater.run(updater.GIT,"ls-remote","--tags","--refs",updater.REMOTE,
                           cwd=DATA,timeout=25)
        latest = updater.newest(refs,current)
        reply = dict(current=current,latest=latest)
        if latest != current:
            token = secrets.token_urlsafe(24)
            self.pending = (generation,latest,token,time.monotonic()+180,current)
            reply["token"] = token
        return reply

    def install(self, generation, body, authorized):
        offer, self.pending = self.pending,None
        if not offer:
            raise ValueError("Check for updates first.")
        owner, tag, token, expires, current = offer
        if (generation != owner or time.monotonic() >= expires or
                body != {"confirm":tag,"token":token}):
            raise ValueError("Update confirmation expired.")
        stage(tag,current,authorized)
        return {"installed":tag}


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["check"]:
        info = Offer().check("local")
        print(info["latest"] if "token" in info else "")
    elif len(sys.argv)==3 and sys.argv[1]=="install":
        stage(sys.argv[2],installed(DATA),lambda: True)
    else:
        sys.exit(2)

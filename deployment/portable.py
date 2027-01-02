"""One account, offline. No shell, service control, remote transport or in-place restore."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
import warnings

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import snapshot as snap
else:
    from . import snapshot as snap

R, C, require = snap.REMOTE, snap.CONFIG, snap.require
APP = Path("Applications/Lemma.app")
BINARY = APP/"Contents/MacOS/Lemma"
PLIST = Path("Library/Preferences/local.intelligence.desktop.plist")
WORKER = set("""chat_contract conversation documents identity library_search local_intelligence
memory remote_chat remote_service trusted web_release history""".split())
CORE = {m+".py" for m in WORKER} | set("""scripts/updater.py personality.md VERSION COMMIT
release.pub verify-browser LICENSE THIRD_PARTY_NOTICES.md trusted_phone/app.js
trusted_phone/style.css trusted_phone/index.html trusted_phone/zh-Hans/index.html""".split())
NATIVE = {"Contents/Resources/"+f for f in CORE | {"remote_settings.py", "desktop.py",
          "updater.py", "Lemma.icns", "python-path"}} | {"Contents/MacOS/Lemma",
          "Contents/Info.plist", "Contents/_CodeSignature/CodeResources"}
REVIEW = Path("review/preferences-and-grants.json")
EXTRA = {REVIEW, C/"models.json"}
LIMIT = 16 * 1024**3


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def include(item):
    if any(part in {"__pycache__", ".DS_Store", ".git", ".cache"} or
           part.endswith((".pyc", ".tmp", ".swp")) for part in item.parts):
        return False
    if item in snap.FILES or item in snap.DATABASES or item in EXTRA:
        return True
    if item.is_relative_to(APP):
        return str(item.relative_to(APP)) in NATIVE
    if item.parent in (R/"Documents", R/"Notes"):
        return not item.name.startswith(".") and item.suffix.lower() in (".txt", ".md")
    if item.is_relative_to(R/"Recovery"):
        return str(item.relative_to(R/"Recovery")) in ("web_release.py", "scripts/updater.py")
    if item.is_relative_to(R):
        match = re.fullmatch(r"(?:previous-[a-z0-9_]+/)?app/(.+)", str(item.relative_to(R)))
        return bool(match and match[1] in CORE)
    return False


def private_input(home, item):
    path = home/item
    require(path.resolve() == path)
    if not os.path.lexists(path):
        return None
    snap.private_history(path)
    require(path.stat().st_size <= 1024**2)
    return path.read_bytes()


def review(home):
    # Never back up an enrollable registry, invitation, browser key or pending request.
    state = json.loads(private_input(home, R/"trust.json") or b"{}")
    devices = ([state["browser"]] if "browser" in state else []) + state.get("devices", [])
    require(len(devices) <= 8)
    records = []
    for device in devices:
        grants = {k: device[k] for k in ("name", "until", "access", "history", "memory") if k in device}
        grants["fingerprint"] = hashlib.sha256(device["key"].encode()).hexdigest()
        grants["updates"] = {k: device["updates"][k] for k in ("channel", "limit")
                             if k in device.get("updates", {})}
        records.append(grants)
    prefs = private_input(home, PLIST)
    values = plistlib.loads(prefs) if prefs else {}
    return {"inactive": True, "devices": records,
            "secondary_binding_required": (home/R/"secondary.json").exists(),
            "preferences": {k: values[k] for k in ("defaultChatMode", "dailyUpdates") if k in values}}


def slot_digest(folder):
    # Same sorted name/content digest as the frozen supervisor.
    result = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        require(not path.is_symlink())
        if path.is_file():
            require(path.stat().st_uid == os.getuid() and path.stat().st_nlink == 1)
            result.update(str(path.relative_to(folder)).encode() + b"\0")
            result.update(bytes.fromhex(digest(path)))
    return result.hexdigest()


def check_layout(root):
    for path in (BINARY, APP/"Contents/Info.plist", R/"app/VERSION",
                 R/"app/remote_service.py", R/"app/release.pub", R/"app/verify-browser"):
        require((root/path).is_file() and (root/path).stat().st_size)
    if (root/R/"Recovery").exists():
        for name in ("web_release.py", "scripts/updater.py"):
            require((root/R/"Recovery"/name).is_file())
    state = root/R/"release-state"
    require(state.resolve() == state)
    if state.exists():
        previous = json.loads(state.read_bytes()).get("previous")
        if previous:
            require(re.fullmatch("previous-[a-z0-9_]+", previous["slot"]))
            app = root/R/previous["slot"]/"app"
            require(app.resolve() == app and (app/"VERSION").is_file() and not (app/"VERSION").is_symlink())
            require((app/"VERSION").read_text().strip() == previous["version"])
            require((app/"remote_service.py").is_file())
            require(previous["digest"] == slot_digest(app))


def safe_content(path):
    # Also check transformed copies and supplemental files. Never print matching content.
    tail = b""
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            data = tail + block
            require(not re.search(rb"-----BEGIN [^-\r\n]*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[a-zA-Z0-9_]{20,}", data))
            tail = data[-256:]


def legacy_slot(home):
    # 0.7.1 leaves an unindexed previous-*/app. Never guess between old slots.
    state = home/R/"release-state"
    if state.exists() and json.loads(state.read_bytes()).get("previous"):
        return None
    slots = [p.name for p in (home/R).glob("previous-*") if (p/"app").exists()]
    require(len(slots) <= 1)
    if slots:
        app = home/R/slots[0]/"app"
        require(app.resolve() == app and (app/"remote_service.py").is_file())
        return slots[0]


def pack(home, work):
    require(home == home.resolve() and not (home/R/"interrupted-job").exists())
    require((home/R).resolve() == home/R)
    state = home/R/"release-state"
    require(state.resolve() == state)
    if os.path.lexists(state):
        require(state.is_file() and state.stat().st_uid == os.getuid() and state.stat().st_nlink == 1)
    tree = work/"payload"
    tree.mkdir(mode=0o700)
    slot = legacy_slot(home)
    snap.write_copy("backup", "account", home, tree/"account", include=include, legacy_slot=slot)
    if (home/R/"Recovery").exists():
        require((tree/"account"/R/"Recovery").is_dir())
    require(legacy_slot(tree/"account") == slot)
    account = tree/"account"
    check_layout(account)
    (tree/REVIEW).parent.mkdir()
    (tree/REVIEW).write_text(json.dumps(review(home), allow_nan=False))
    models = private_input(home, C/"models.json")
    if models is not None:
        (tree/C).mkdir(parents=True, exist_ok=True)
        (tree/C/"models.json").write_bytes(models)
    manifest = {"version": 1, "created": int(time.time()), "scope": "account", "files": {}}
    with zipfile.ZipFile(work/"data.zip", "x", allowZip64=True) as archive:
        for path in sorted(tree.rglob("*")):
            if path.is_file():
                safe_content(path)
                name = str(path.relative_to(tree))
                manifest["files"][name] = [digest(path), bool(path.stat().st_mode & 0o100)]
                archive.write(path, name)
        archive.writestr("manifest", json.dumps(manifest, sort_keys=True))
    return manifest


def unpack(work):
    tree = work/"unpacked"
    tree.mkdir(mode=0o700)
    with zipfile.ZipFile(work/"data.zip") as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and len(names) <= 20000)
        require(sum(entry.file_size for entry in archive.infolist()) <= LIMIT)
        require(archive.getinfo("manifest").file_size <= 8*1024**2)
        manifest = json.loads(archive.read("manifest"))
        require(manifest["version"] == 1 and manifest["scope"] == "account")
        require(set(names) == set(manifest["files"]) | {"manifest"} and str(REVIEW) in names)
        for name, (expected, executable) in manifest["files"].items():
            item = Path(name)
            require(not item.is_absolute() and ".." not in item.parts and str(item) == name)
            require(item in EXTRA or name in ("account/inventory", "account/verified") or
                    (item.is_relative_to("account") and include(item.relative_to("account"))))
            path = tree/item
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with archive.open(name) as src, path.open("xb") as out:
                shutil.copyfileobj(src, out)
            path.chmod(0o700 if executable else 0o600)
            require(digest(path) == expected)
            safe_content(path)
    require(json.loads((tree/REVIEW).read_bytes())["inactive"] is True)
    require(json.loads((tree/"account/inventory").read_bytes())["format"] == 2)
    restored = work/"inspection"
    restored.mkdir(mode=0o700)
    check_layout(tree/"account")
    snap.write_copy("restore", "account", tree/"account", restored/"account",
                    legacy_slot=legacy_slot(tree/"account"))
    check_layout(restored/"account")
    for item in EXTRA:
        if (tree/item).exists():
            target = restored/item if item == REVIEW else restored/"account"/item
            target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            (tree/item).rename(target)
    (restored/"manifest").write_text(json.dumps(manifest, sort_keys=True))
    return restored


def crypt(work, secret, source, target, encrypt):
    require(len(secret) >= 16 and not any(c in secret for c in "\r\n\0"))
    args = ["gpg", "--homedir", str(work), "--no-options", "--batch", "--no-symkey-cache",
            "--pinentry-mode", "loopback", "--passphrase-fd", "0", "--output", str(target)]
    args += ["--cipher-algo", "AES256", "--symmetric"] if encrypt else ["--decrypt"]
    subprocess.run([*args, str(source)], input=secret.encode()+b"\n", check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def new_path(path):
    # macOS mktemp commonly returns /var/folders through the /private/var alias.
    require(path.name not in ("", ".", ".."))
    return path.parent.resolve(strict=True)/path.name


def export(home, output, secret):
    output = new_path(output)
    require(not os.path.lexists(output))
    require(not any(output.is_relative_to(home/folder) for folder in (R, APP, C)))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        require(not any(work.is_relative_to(home/folder) for folder in (R, APP, C)))
        pack(home, work)
        unpack(work)
        with tempfile.TemporaryDirectory(dir=output.parent) as stage:
            sealed = Path(stage)/"sealed"
            crypt(work, secret, work/"data.zip", sealed, True)
            with sealed.open("rb+") as f:
                os.fsync(f.fileno())
            os.link(sealed, output)
    return digest(output)


def inspect(source, receipt, secret, destination=None):
    require(source.is_file() and not source.is_symlink() and digest(source) == receipt)
    if destination:
        destination = new_path(destination)
        require(not any(destination.is_relative_to(Path.home()/folder) for folder in (R, APP, C)))
        require(destination.parent.resolve(strict=True) == destination.parent and
                not os.path.lexists(destination))
    with tempfile.TemporaryDirectory(dir=destination.parent if destination else None) as tmp:
        work = Path(tmp).resolve()
        crypt(work, secret, source, work/"data.zip", False)
        require(digest(source) == receipt)
        restored = unpack(work)
        if destination:
            require(not os.path.lexists(destination))
            restored.rename(destination)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["export", "verify", "restore"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--into", type=Path)
    args = parser.parse_args()
    try:
        require(sys.stdin.isatty() and os.geteuid() != 0)
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Backup passphrase (16+ characters): ")
        if args.operation == "export":
            require(not args.into and not args.sha256 and password == getpass.getpass("Repeat: "))
            print("Independent receipt SHA-256", export(Path.home(), args.archive.absolute(), password))
        else:
            require(bool(args.into) == (args.operation == "restore"))
            inspect(args.archive.absolute(), args.sha256, password, args.into and args.into.absolute())
            print("Verified isolated restoration. Pairing remains disabled.")
    except Exception:
        sys.exit("Stopped. Check GnuPG, receipt, password, storage, permissions and snapshot integrity.")

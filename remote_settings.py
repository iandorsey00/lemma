"""Local-only helper bundled with the Mac app. No HTTP dispatch."""
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chat_contract import LIBRARIES
from documents import chunks
from library_search import FLAGS, MAX_CHUNKS, MAX_FILE, MAX_TOTAL, collect, key
from trusted import Registry, HISTORY_RIGHTS, active_devices, display_name
from web_release import DATA, installed, updater, device_for


def eligible(name):
    return (name.isprintable() and not name.startswith(".") and "/" not in name
            and Path(name).suffix.lower() in {".md", ".txt"})


def selection(path, folder):
    """Snapshot just the selected file or immediate text children of a folder."""
    if not path.is_absolute() or path.is_symlink() or path.resolve() != path:
        raise ValueError("Select a local file or directory")
    if folder != path.is_dir():
        raise ValueError("Selection changed")
    if folder and path in (Path.home(), Path("/")):
        raise ValueError("Choose a dedicated folder")
    parent = os.open(path if folder else path.parent, FLAGS | os.O_DIRECTORY)
    try:
        if folder and os.fstat(parent).st_uid != os.getuid():
            raise PermissionError("Choose your own folder")
        names = os.listdir(parent) if folder else [path.name]
        if len(names) > 5000:
            raise ValueError("Folder too large")
        files = {}
        total = 0
        for name in names:
            if not eligible(name):
                continue
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
                continue
            total += info.st_size
            if info.st_size > MAX_FILE or total > MAX_TOTAL or len(files) >= 250:
                raise ValueError("Selection too large")
            with os.fdopen(os.open(name, FLAGS, dir_fd=parent), "rb") as stream:
                current = os.fstat(stream.fileno())
                if not os.path.samestat(current, info) or current.st_nlink != 1:
                    raise ValueError("Selection changed")
                data = stream.read(info.st_size + 1)
                if len(data) != info.st_size or not next(chunks(Path(name).suffix.lower(), data), None):
                    raise ValueError("Invalid text")
                files[name] = data
        if not files:
            raise ValueError("No text selected")
        return files
    finally:
        os.close(parent)


def inventory(folder):
    if not os.path.lexists(folder):
        return []
    fd = os.open(folder, FLAGS | os.O_DIRECTORY)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError("Unsafe library")
        names = []
        for name in os.listdir(fd):
            if eligible(name):
                entry = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if (stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1
                        and entry.st_uid == os.getuid() and not entry.st_mode & 0o077):
                    names.append(name)
        return sorted(names)
    finally:
        os.close(fd)


def add(folder, names, files):
    # Stage and validate the entire batch before making any entry visible.
    if len(names) + len(files) > 250 or len(set(map(key, names + list(files)))) != len(names) + len(files):
        raise ValueError("Duplicate name or full library")
    folder.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        for name, data in files.items():
            with (stage / name).open("xb") as output:
                os.fchmod(output.fileno(), 0o600)
                output.write(data)
        fd = os.open(folder, FLAGS | os.O_DIRECTORY)
        try:
            existing, _, _ = collect(fd, private_text=True)
            count = len(existing)
            total = sum(os.stat(n, dir_fd=fd, follow_symlinks=False).st_size for n in names)
            for name, data in files.items():
                total += len(data)
                for _ in chunks(Path(name).suffix.lower(), data):
                    count += 1
                    if count > MAX_CHUNKS or total > MAX_TOTAL:
                        raise ValueError("Library too large")
            added = []
            try:
                for name in files:
                    os.link(stage / name, name, dst_dir_fd=fd)
                    added.append(name)
                    (stage / name).unlink()
            except BaseException:
                for name in added:
                    os.unlink(name, dir_fd=fd)
                raise
        finally:
            os.close(fd)


def recovery_ready(root):
    """A legacy supervisor only knows the original pairing."""
    try:
        candidate, agent = root/"app/web_release.py", root/"Recovery/web_release.py"
        return candidate.is_file() and agent.is_file() and candidate.read_bytes()==agent.read_bytes()
    except OSError:
        return False


def manage(db, request):
    action = request["action"]
    generation = request.get("generation")
    code = None
    if action == "invite":
        code = db.invite(request["name"])
    elif action == "revokeAll":
        db.revoke()
    elif action == "revoke":
        if not generation or not isinstance(request.get("revision"),str):
            raise ValueError("Select a device")
        db.revoke(generation, request["revision"])
    elif action in ("rename", "updates"):
        with db.locked(True) as state:
            device = device_for(state, generation)
            if (device.get("until",0) <= time.time() or device.get("revision","") != request["revision"]):
                raise ValueError("Refresh pairing")
            if action == "rename":
                name = display_name(request["name"])
                if any(d is not device and d.get("name","Browser 1").casefold()==name.casefold()
                       for d in active_devices(state)):
                    raise ValueError("Duplicate device label")
                device["name"] = name
            elif request["limit"] == "off":
                device.pop("updates",None)
            else:
                if request["limit"] not in updater.CHANNELS or not recovery_ready(db.root):
                    raise ValueError("Refresh recovery before enabling updates")
                device["updates"] = dict(limit=request["limit"],channel="stable",revision=secrets.token_hex(16))
            device["revision"] = secrets.token_hex(16)
    elif action in ("history", "memory"):
        rights = request[action]
        choices = HISTORY_RIGHTS if action == "history" else ("read", "write")
        if not set(rights) <= set(choices) or (rights and "read" not in rights):
            raise ValueError("Invalid grants")
        with db.locked(True) as state:
            device = device_for(state, generation)
            if (device.get("generation") != request["generation"] or
                    device.get("until", 0) <= time.time() or device.get("revision", "") != request["revision"]):
                raise ValueError("Refresh pairing")
            device[action] = sorted(set(rights))
            device["revision"] = secrets.token_hex(16)
    elif action == "access":
        db.set_access(request["generation"], request["access"],
                      expected_revision=request["revision"])
    elif action in ("add", "remove"):
        folder = db.root / LIBRARIES[request["mode"]]
        if action == "add":
            files = selection(Path(request["path"]), request["folder"])
        with db.locked(True) as state:
            browser = device_for(state, generation)
            if (browser.get("generation") != request["generation"]
                    or browser.get("until", 0) <= time.time()
                    or browser.get("revision", "") != request["revision"]):
                raise ValueError("Refresh before editing")
            names = inventory(folder)
            if action == "add":
                add(folder, names, files)
            else:
                name = request["name"]
                if name not in names:
                    raise ValueError("Unknown entry")
                archive = Path(tempfile.mkdtemp(prefix="removed-", dir=db.root))
                (folder / name).rename(archive / name)
            for other in active_devices(state):
                if other is browser or request["mode"] in other.get("access", []):
                    other["revision"] = secrets.token_hex(16)
    elif action != "status":
        raise ValueError("Unknown action")
    with db.locked() as state:
        active = active_devices(state)
        summary = dict(devices=[dict(generation=d["generation"],name=d.get("name","Browser 1"),
                                     last=d.get("last"),expires=d["until"]) for d in active],
                       recoveryReady=recovery_ready(db.root), code=code)
        if not active:
            return dict(summary,paired=False)
        device = next((d for d in active if d["generation"]==generation),active[0])
        libraries = {}
        for mode, name in LIBRARIES.items():
            try:
                libraries[mode] = inventory(db.root / name)
            except OSError:
                # A damaged library must never prevent permission revocation.
                continue
        return dict(summary,paired=True,limit=device.get("updates",{}).get("limit","off"), generation=device["generation"], revision=device.get("revision", ""),
                    access=device.get("access", []), history=device.get("history", []),
                    libraries=libraries, memory=device.get("memory", []))


if __name__ == "__main__":
    os.umask(0o077)
    if updater.web_version(installed(DATA))[:3] < (0, 8, 0):
        print(json.dumps({"upgrade": True}))
    else:
        request = json.load(sys.stdin)
        multiple = updater.web_version(installed(DATA))[:3] >= (0, 11, 0)
        if not multiple and request["action"] in ("invite","updates","rename","revoke","revokeAll"):
            sys.exit("Upgrade the worker first")
        supported = (DATA / "app/history.py").is_file() and updater.web_version(installed(DATA))[:3] >= (0, 9, 0)
        if request.get("action") == "history" and request.get("history") and not supported:
            sys.exit("History requires an updated worker")
        reply = manage(Registry(DATA), request)
        if multiple:
            reply["multiple"] = True
        elif not reply.get("paired"):
            # Preserve the 0.8 desktop bridge's exact unpaired reply.
            reply = {"paired":False}
        if reply.get("paired"):
            reply["historySupported"] = supported
            reply["memorySupported"] = updater.web_version(installed(DATA))[:3] >= (0, 10, 0)
        print(json.dumps(reply))

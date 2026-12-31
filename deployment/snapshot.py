"""Offline copy to owner-provided encrypted storage. Never restore in place."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

REMOTE = Path("Library/Application Support/Lemma/Remote")
CONFIG = Path(".config/local-intelligence")
SIGNER = Path(".lemma-authority")
PUBLIC = {"authority.json", "credential.json", "history.json", "revocations.log", "SUSPENDED"}
FILES = [CONFIG / p for p in ("settings/personal.json", "settings/work.json", "settings/logo.png",
                              "memory-personal.json", "memory-work.json", "user-profile.md", "wallpaper.jpg")]
FILES += [REMOTE / p for p in ("release-events", "release-state", "wallpaper.jpg")]
TREES = [REMOTE / p for p in ("app", "Recovery", "Notes", "Documents")] + [Path("Applications/Lemma.app")]


def require(condition):
    if not condition:
        raise ValueError("Unsafe or inconsistent snapshot")


def paths(root, scope):
    if scope == "signer":
        items = [SIGNER / p for p in sorted(PUBLIC)]
        require((root/SIGNER/"authority.json").is_file())
    else:
        require(scope == "account" and (root/REMOTE/"app/VERSION").is_file())
        require(not (root/REMOTE/"jobs/current").exists())
        items = FILES.copy()
        previous = root/REMOTE/"release-state"
        trees = TREES.copy()
        if previous.exists():
            slot = json.loads(previous.read_bytes()).get("previous", {}).get("slot")
            if slot:
                require(re.fullmatch("previous-[a-z0-9_]+", slot))
                trees.append(REMOTE/slot/"app")
        for tree in trees:
            base = root/tree
            require(base.resolve() == base)
            if base.exists():
                require(base.is_dir())
                for parent, dirs, files in os.walk(base, onerror=raise_error):
                    for name in dirs:
                        require(not (Path(parent)/name).is_symlink())
                    items.extend((Path(parent)/name).relative_to(root) for name in files)
    for item in items:
        path = root/item
        require(path.resolve() == path)
        if path.exists():
            yield item


def raise_error(error):
    raise error


def snapshot(operation, scope, source, destination):
    require(operation in ("backup", "restore"))
    root, out = source.resolve(strict=True), destination.absolute()
    require(out.parent.resolve(strict=True) == out.parent and not out.exists())
    require(not out.is_relative_to(root) and not root.is_relative_to(out))
    # Restores always land in a fresh, inactive staging directory.
    expected = None
    if operation == "restore":
        index = root/"inventory"
        require(index.is_file() and not index.is_symlink())
        expected = json.loads(index.read_bytes())
    inventory = {"format": 1, "scope": scope, "files": {}}
    items = list(paths(root, scope))
    out.mkdir(mode=0o700)
    for item in items:
        path = root/item
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid())
        require(path.suffix.lower() not in (".pem", ".key", ".p8", ".p12", ".pfx"))
        data = path.read_bytes()
        require(not re.search(rb"-----BEGIN [^-\r\n]*PRIVATE KEY-----", data))
        if scope == "signer" and item.name == "authority.json":
            require(set(json.loads(data)) == {"origin", "login", "appId", "installationId",
                                              "signingKey", "appKey", "pin"})
        record = [hashlib.sha256(data).hexdigest(), bool(info.st_mode & 0o100)]
        inventory["files"][str(item)] = record
        if expected is not None:
            require(expected["files"][str(item)] == record)
        dest = out/item
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)
        dest.chmod(0o700 if record[1] else 0o600)
        require(hashlib.sha256(dest.read_bytes()).hexdigest() == record[0])
    if operation == "restore":
        require(inventory == expected)
        if scope == "signer":
            (out/SIGNER/"SUSPENDED").write_text("suspended")
    else:
        (out/"inventory").write_text(json.dumps(inventory, sort_keys=True))
    (out/"verified").touch(mode=0o600, exist_ok=False)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        action, kind, *args = sys.argv[1:]
        if action == "backup":
            target, = args
            source = Path.home()
        else:
            location, target = args
            source = Path(location)
            require((source/"verified").is_file())
        snapshot(action, kind, source, Path(target))
        print("Copy verified. Keep encrypted and offline. Restore requires manual review.")
    except Exception:
        sys.exit("Copy incomplete. Check scope, empty destination, ownership, links, file types and free space.")

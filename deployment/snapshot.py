"""Offline copy to owner-provided encrypted storage. Never restore in place."""
from contextlib import closing
import shutil
import sqlite3
import tempfile
import time
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

if __package__:
    from . import history_schema, memory_format
else:
    # The owner wizard invokes this reviewed script in isolated Python mode.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import history_schema, memory_format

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


def paths(root, scope, legacy_slot=None):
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
        if legacy_slot:
            require(re.fullmatch("previous-[a-z0-9_]+", legacy_slot))
            require(not previous.exists() or not json.loads(previous.read_bytes()).get("previous"))
            trees.append(REMOTE/legacy_slot/"app")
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


HISTORY = REMOTE/"Conversations"
DATABASES = [HISTORY/f"{scope}.sqlite" for scope in ("personal", "work")]


def private_history(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(path.resolve() == path and kind(info.st_mode) and info.st_uid == os.getuid()
            and not info.st_mode & 0o077 and (directory or info.st_nlink == 1))


def structure(db):
    # Compare with DDL produced by this SQLite engine. Include automatic indexes,
    # partial predicates, column defaults, UNIQUE, AUTOINCREMENT and FK actions.
    definitions = db.execute("""SELECT type,name,tbl_name,sql FROM sqlite_master
        WHERE name NOT IN ('sqlite_stat1','sqlite_stat4') ORDER BY type,name""")
    return [(kind, name, table, sql) for kind, name, table, sql in definitions]


def validate(db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    require(version in history_schema.SCHEMAS)
    with closing(sqlite3.connect(":memory:")) as reference:
        for level in range(1, version+1):
            for sql in history_schema.SCHEMAS[level]:
                reference.execute(sql)
        if structure(reference) != structure(db):
            # Only the 7E additive extension is allowed on an existing v2.
            require(version == 2)
            # Build the latest shape from scratch without touching an archive.
            with closing(sqlite3.connect(":memory:")) as latest:
                history_schema.migrate(None, latest)
                require(structure(latest) == structure(db))
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
    require(db.execute("PRAGMA foreign_key_check").fetchone() is None)
    return version


def checked_history(path):
    # Work only within the encrypted staging tree. A migration can itself create
    # a backup. Neither that backup nor the migrated probe enters the inventory.
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        probe = Path(scratch)/"probe.sqlite"
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db, \
                closing(sqlite3.connect(probe)) as trial:
            for connection in (db, trial):
                connection.execute("PRAGMA trusted_schema=OFF")
                connection.execute("PRAGMA temp_store=MEMORY")
                connection.execute("PRAGMA foreign_keys=ON")
            version = validate(db)
            db.backup(trial)
            history_schema.migrate(probe, trial)
            require(validate(trial) == history_schema.SCHEMA)
            trial.execute("SELECT preference FROM chats LIMIT 0")
            return version


def copy_history(source, dest, backup):
    private_history(source)
    require(source.stat().st_size > 0)
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = Path(str(source)+suffix)
        if os.path.lexists(sidecar):
            require(backup)
            private_history(sidecar)
    dest.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    dest.touch(mode=0o600, exist_ok=False)
    if backup:
        # Use SQLite's consistent read, including committed WAL pages. Bound busy retries.
        deadline = time.monotonic() + 120
        def progress(status, remaining, total):
            if time.monotonic() > deadline:
                raise TimeoutError
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro", uri=True)) as db, \
                closing(sqlite3.connect(dest)) as copy:
            db.execute("PRAGMA trusted_schema=OFF")
            db.backup(copy, pages=256, progress=progress)
            copy.execute("PRAGMA trusted_schema=OFF")
            require(copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0] == "delete")
            # VACUUM can rebuild a damaged index. Reject damage first.
            validate(copy)
            copy.execute("VACUUM")
    else:
        # Preserve exact archived bytes for inventory verification.
        shutil.copyfile(source, dest)
    digest = hashlib.sha256()
    tail = b""
    with dest.open("rb+") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            data = tail + block
            require(not re.search(rb"-----BEGIN [^-\r\n]*PRIVATE KEY-----", data))
            tail = data[-256:]
            digest.update(block)
        os.fsync(stream.fileno())
    return digest.hexdigest()


def histories(root, out, inventory, expected):
    folder = root/HISTORY
    if os.path.lexists(folder):
        private_history(folder, directory=True)
    for item in DATABASES:
        path = root/item
        if not os.path.lexists(path):
            require(not any(os.path.lexists(Path(str(path)+s)) for s in ("-wal", "-shm", "-journal")))
            continue
        record = [copy_history(path, out/item, expected is None), False]
        if expected is not None:
            require(expected["files"].get(str(item)) == record)
        inventory["files"][str(item)] = record
        inventory["history"][item.name] = checked_history(out/item)


def snapshot(operation, scope, source, destination):
    require(operation in ("backup", "restore"))
    root, out = source.resolve(strict=True), destination.absolute()
    require(out.parent.resolve(strict=True) == out.parent and not out.exists())
    require(not out.is_relative_to(root) and not root.is_relative_to(out))
    require(not out.is_symlink() and not out.name.startswith(".incomplete-"))
    # A crash never publishes a partial destination. A retry uses fresh staging.
    with tempfile.TemporaryDirectory(prefix=".incomplete-", dir=out.parent) as tmp:
        stage = Path(tmp)/"copy"
        write_copy(operation, scope, root, stage)
        require(not os.path.lexists(out))
        stage.rename(out)


def write_copy(operation, scope, root, out, *, include=None, legacy_slot=None):
    # Restores always land in a fresh, inactive staging directory.
    expected = None
    if operation == "restore":
        require(not root.parent.name.startswith(".incomplete-"))
        marker = root/"verified"
        require(marker.is_file() and not marker.is_symlink())
        index = root/"inventory"
        require(index.is_file() and not index.is_symlink())
        expected = json.loads(index.read_bytes())
    inventory = {"format": 1, "scope": scope, "files": {}}
    items = list(paths(root, scope, legacy_slot))
    if include is not None:
        items = [item for item in items if include(item)]
    out.mkdir(mode=0o700)
    if scope == "account" and (expected is None or expected.get("format") == 2):
        inventory.update(format=2, history={})
        histories(root, out, inventory, expected)
    elif scope == "account":
        require(not os.path.lexists(root/HISTORY))
    for item in items:
        path = root/item
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid())
        require(path.suffix.lower() not in (".pem", ".key", ".p8", ".p12", ".pfx"))
        is_memory = item in (CONFIG/"memory-personal.json", CONFIG/"memory-work.json")
        if is_memory:
            private_history(path)
            require(info.st_size <= memory_format.FILE_LIMIT)
        data = path.read_bytes()
        output = data
        if is_memory:
            text = data.decode("utf-8-sig")
            scope_name = item.stem.removeprefix("memory-")
            safe = memory_format.decode(text, scope_name)
            # Check old archive digests against ORIGINAL bytes. Publish a
            # conservative classification only in the new, private copy.
            if safe != json.loads(text):
                memory_format.validate(safe, scope_name)
                output = json.dumps(safe, ensure_ascii=False, indent=2).encode()
                if expected is None:
                    data = output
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
            f.write(output)
            f.flush()
            os.fsync(f.fileno())
        dest.chmod(0o700 if record[1] else 0o600)
        require(dest.read_bytes() == output)
    if operation == "restore":
        require(inventory == expected)
        if scope == "signer":
            (out/SIGNER/"SUSPENDED").write_text("suspended")
    else:
        with (out/"inventory").open("x") as stream:
            json.dump(inventory, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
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

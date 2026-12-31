"""Pinned migration excerpt from the 0.9.1 history reader.

Offline backups must work without a checkout, web installation, or importing
anything from the source account. deployment/rehearse.py checks this excerpt
against the reviewed application Git object. Keep the block verbatim.
"""
import contextlib
import os
import secrets
import sqlite3
import stat

SCHEMA = 2
SCHEMAS = {
    1: [
        """CREATE TABLE chats(id TEXT PRIMARY KEY, title TEXT, manual INTEGER DEFAULT 0,
        created REAL, updated REAL, rev INTEGER DEFAULT 1, pinned INTEGER DEFAULT 0,
        archived INTEGER DEFAULT 0, source TEXT, stamp TEXT)""",
        """CREATE TABLE turns(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE,
        chat TEXT REFERENCES chats ON DELETE CASCADE, question TEXT, answer TEXT DEFAULT '',
        status TEXT, model TEXT, created REAL, changed REAL, refs TEXT DEFAULT '[]')""",
        "CREATE INDEX timeline ON turns(chat,seq)",
        "CREATE INDEX recent ON chats(archived,pinned DESC,updated DESC,id)",
        "CREATE TABLE requests(id TEXT PRIMARY KEY, digest TEXT, target TEXT)"
    ],
    2: ["ALTER TABLE turns ADD COLUMN superseded INTEGER NOT NULL DEFAULT 0",
        "CREATE INDEX active ON turns(status) WHERE status='generating'"]
}


def require(ok):
    if not ok:
        raise ValueError("Invalid or stale request")


def private(path):
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CREAT | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
            info.st_uid != os.getuid() or info.st_mode & 0o077):
        os.close(fd)
        raise PermissionError
    return os.fdopen(fd, "rb+")


def migrate(path, db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA:
        raise RuntimeError("Newer history format")
    # Backwards-readable extension. 0.9.0 names columns on INSERT and ignores extras.
    extend = SCHEMA >= 2 and not any(row[1] == "preference" for row in db.execute("PRAGMA table_info(chats)"))
    if version == SCHEMA and not extend:
        return
    if version or db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
        backup = path.with_suffix(".before-%d-%s.sqlite" % (version, secrets.token_hex(6)))
        private(backup).close()
        with contextlib.closing(sqlite3.connect(backup)) as copy:
            db.backup(copy)
            require(copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
        require(version > 0)
    db.execute("BEGIN IMMEDIATE")
    for level in range(version + 1, SCHEMA + 1):
        for sql in SCHEMAS[level]:
            db.execute(sql)
        db.execute(f"PRAGMA user_version={level}")
    if extend:
        db.execute("ALTER TABLE chats ADD COLUMN preference TEXT NOT NULL DEFAULT 'quality'")
    db.commit()

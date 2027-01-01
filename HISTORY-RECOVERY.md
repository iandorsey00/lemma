# Conversation backup and recovery

This supplements the independent deployment recovery guide. The earlier deployment snapshot kit does **not** back up these databases. Code rollback does not restore deleted conversations. FileVault and owner-only permissions protect local files. SQLite does not encrypt them itself.

## Backup

Use a trusted encrypted offline volume. Keep each macOS account separate. Finish generation and close saved chats first. Run in the intended account with its usual Python 3. Replace the example mount point. The command requires an existing mounted volume and creates a new private directory. It reads only the two history databases and validates each SQLite snapshot. Retain only completed sets. Keep credentials and signing keys out of this backup.

```sh
python3 -IB - "/Volumes/EncryptedBackup" <<'PY'
import contextlib, os, pathlib, sqlite3, sys, tempfile
os.umask(0o077)
volume = pathlib.Path(sys.argv[1])
if not volume.is_mount():
    sys.exit("Mount the encrypted backup volume first")
root = pathlib.Path.home() / "Library/Application Support/Lemma/Remote/Conversations"
out = pathlib.Path(tempfile.mkdtemp(prefix="history-", dir=volume))
for name in ("personal.sqlite", "work.sqlite"):
    src = root / name
    if src.is_symlink() or src.resolve() != src:
        sys.exit("Unexpected path")
    if not src.exists():
        continue
    with contextlib.closing(sqlite3.connect(src.as_uri()+"?mode=ro", uri=True)) as db, \
         contextlib.closing(sqlite3.connect(out / name)) as copy:
        db.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            sys.exit("Incomplete backup")
        print(name, "schema", copy.execute("PRAGMA user_version").fetchone()[0])
if not list(out.glob("*.sqlite")):
    sys.exit("No saved history found")
print("Completed", out.name)
PY
```

Record the account, date, expected files, schema and app versions offline. Test restore before rotating older copies. Eject the volume.

## Recovery order

1. Try restoring known-good code first. Older pre-history builds ignore this directory. A newer unknown database version blocks saved chat access. Use a compatible reader. Never edit user_version manually.
2. If a migration fails, preserve the entire directory, including journals. The shared schema lock serializes access. Before upgrading an existing version, the app makes an integrity-checked SQLite snapshot named like personal.before-1-RANDOM.sqlite. DDL and version changes commit together. Resolve disk or permission issues before retrying.
3. Restore only trusted copies. Rehearse on an isolated offline account with the worker disabled. On a real restore, revoke history grants first, quit Lemma, ensure generation has stopped, and log out the affected account to stop its LaunchAgents. Use trusted local assistance to keep clients offline throughout recovery.
4. With no open clients, move the existing Conversations directory intact to protected quarantine. Create a fresh Conversations directory at the same location under the intended account with mode 0700. Restore both scopes that should exist from verified snapshots, naming the files personal.sqlite and work.sqlite with mode 0600 and correct account ownership. Never combine journals, lock files or databases from different backups. If only one scope is damaged, take a fresh snapshot of the healthy one before moving anything.
5. Open offline with compatible code. Verify integrity, latest expected turns, separate scopes, historical citations and a test follow-up. An abandoned generating turn should become interrupted. Review restored content before reauthorizing remote access. If checks fail, close all clients again and retain both sets for diagnosis.

Restoring an old copy loses later edits and may resurrect deleted chats. Deletion removes active rows, references and search hits together. Free pages, rollback journals, migration copies, OS snapshots, backups, exports and previously viewed content can survive. There is no separate summary, search index or attachment store to purge. Retire independent copies deliberately. No secure-erasure guarantee.

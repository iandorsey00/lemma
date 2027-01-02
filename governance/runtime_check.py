"""Exercise the linked Python SQLite library with disposable files only."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deployment.history_schema import migrate, require


def check():
    print("Python", sys.version.split()[0], "SQLite", sqlite3.sqlite_version)
    require(sys.version_info >= (3, 10))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"personal.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            migrate(path, db)
            # The frozen candidate runs test_models during pre-install.
            db.execute("ALTER TABLE chats DROP COLUMN preference")
            db.execute("INSERT INTO chats(id,title) VALUES('demo','example')")
            db.commit()
            migrate(path, db)
            require(db.execute("SELECT preference FROM chats").fetchall() == [("quality",)])
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        backup, = path.parent.glob("personal.before-2-*.sqlite")
        with closing(sqlite3.connect(backup)) as db:
            require(db.execute("SELECT title FROM chats").fetchall() == [("example",)])
    print("Candidate migration, backup and SQLite pre-install operation passed")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, sqlite3.Error):
        sys.exit("STOP. Check this interpreter and its SQLite build before authorizing an update.")

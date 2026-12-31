"""Offline synthetic timing check. Does not contact a model or read account data."""
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from history import Store, recent


def measure(label, fn):
    samples = []
    for _ in range(9):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter()-start)*1000)
    print(label, "median %.2f ms" % statistics.median(samples))


def run():
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp).resolve(), "personal")
        with store.connect(True) as db:
            for i in range(100):
                db.execute("INSERT INTO chats(id,title,created,updated,source,stamp) VALUES(?,?,?,?,?,?)",
                           (str(i), "Weekend plan", i, i, "", ""))
                size = 2000 if not i else 20
                db.executemany("""INSERT INTO turns(chat,id,question,answer,status,created)
                    VALUES(?,?,?,?,'completed',1)""", ((str(i), f"{i}-{j}", f"day {j}",
                    "旅行计划 " + "garden " * 32 + ("蓝桥" if not i and j == 1000 else "")) for j in range(size)))
        def context():
            with store.connect() as db:
                assert len(recent(db, "0")) <= 16
        print("100 conversations · 3,980 turns · one 2,000-turn conversation")
        measure("List first page", lambda: store.request(dict(op="list")))
        measure("Read recent page", lambda: store.request(dict(op="read", id="0")))
        measure("Build context", context)
        measure("Search Chinese substring", lambda: store.request(dict(op="list", query="蓝桥")))
        assert store.request(dict(op="list", query="蓝桥"))["items"][0]["match"] == 1001


if __name__ == "__main__":
    run()

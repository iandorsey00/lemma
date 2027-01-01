import unittest
from unittest.mock import patch

import memory
import test_advanced_memory as fixtures


class Capacity(unittest.TestCase):
    def setUp(self):
        case = self.case = fixtures.Review()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.change("enable")
        self.store = case.store

    def test_boundary_and_atomic_refusal(self):
        with self.store.locked() as data:
            for i in range(500):
                key = str(i+2)
                text = f"{i:03}" + "茶"*42 + "x"*(2+(i<36))
                item = data["items"][key] = dict(text=text, docs=False)
                data["meta"][key] = memory.metadata(item,"manual")
            data["revision"] = 501
            self.store.commit(data)
        change = self.case.change
        for state in ("archived", "outdated"):
            change(state, id="3")
        stats = memory.review(self.store,None,dict(op="list"))["usage"]
        self.assertEqual((stats["count"],stats["used"]), (500,65536))
        original = self.store.path.read_bytes()
        for op,fields,reason in [
            ("legacy", {}, "legacy"),
            ("add", dict(text="more", category="knowledge"), "count"),
            ("edit", dict(id="2",text="a"*133,category="knowledge"), "bytes")
        ]:
            if op=="legacy":
                change("active",id="3")
                original = self.store.path.read_bytes()
            with self.assertRaises(memory.CapacityError) as raised:
                change(op,**fields)
            self.assertEqual(raised.exception.reason, reason)
            self.assertEqual(self.store.path.read_bytes(),original)
        with patch("memory.os.replace",side_effect=OSError), self.assertRaises(OSError):
            change("forget",id="4")
        self.assertEqual(self.store.path.read_bytes(),original)
        change("edit",id="2",text="a"*132,category="knowledge")
        change("add",replace="2",text="替换",category="knowledge")
        self.assertEqual(len(self.store.raw()["items"]),500)
        self.assertLessEqual(sum(len(v["text"].encode()) for v in
            memory.relevant(self.store.load()["items"].values(), "茶")),1024)

    def test_dates_and_restricted_counts(self):
        self.case.change("add",text="coffee",category="knowledge",expires="2000-01-02",review="2000-01-01")
        self.case.change("add",text="tea",category="inference")
        self.assertEqual(self.case.rows()[0]["state"],"expired")
        self.assertEqual(memory.review(self.store,None,dict(op="list"),["memories"])["usage"]["count"],0)
        with self.assertRaises(ValueError):
            self.case.change("legacy")

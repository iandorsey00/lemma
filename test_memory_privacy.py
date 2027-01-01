"""Studio reproductions. Only disposable account fixtures."""
import json
import unittest
from unittest.mock import patch

import history
import memory
import test_advanced_memory as fixtures
from remote_chat import Rejected


class Privacy(unittest.TestCase):
    def setUp(self):
        case = fixtures.Review()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.f = case
        case.change("enable")
        case.grant("access", ["memories"])
        case.grant("memory", ["read", "write"])

    def hidden(self):
        f = self.f
        item, = f.rows()
        self.assertEqual(f.phone(dict(op="list"))["rows"], [])
        self.assertEqual(item["source"], "inferred")
        self.assertEqual(memory.relevant(f.store.load()["items"].values(), "coffee"), [])
        self.assertEqual(memory.records(f.store.load()["items"].values()), [])
        self.assertEqual(history.chat.matching_memories("coffee",False), [])
        self.assertEqual(history.chat.matching_memories("coffee",True)[0]["source"], "inferred")
        state = f.phone(dict(op="list"))
        for op in ("confirm","edit","forget"):
            with self.assertRaises(Rejected):
                f.phone(dict(op=op,id=item["id"],text="Coffee",confirm=op,rev=state["rev"],grant=state["grant"]))

    def test_edited_suggestion(self):
        f = self.f
        f.chat("Remember that I prefer coffee.")
        f.change("approve",id=f.rows()[0]["id"],text="May enjoy coffee",category="inference")
        self.hidden()

    def test_confirmed_to_inference(self):
        f = self.f
        f.chat("Remember that I prefer coffee.")
        f.change("approve",id=f.rows()[0]["id"],text="I prefer coffee",category="preference")
        chat = f.chat("coffee", "memories")
        f.change("edit",id="2",text="May enjoy coffee",category="inference")
        self.hidden()
        remote = history.Store(f.root,"personal",["read","export"],["memories"])
        self.assertNotIn(chat["id"], [r["id"] for r in remote.request(dict(op="list",query="coffee"))["items"]])
        with self.assertRaises(PermissionError):
            remote.request(dict(op="export",id=chat["id"],rev=chat["rev"]))
        f.change("edit",id="2",text="May enjoy coffee",category="preference")
        f.store.run("/correct","2 May prefer coffee")
        self.hidden()
        f.change("confirm",id="2")
        self.assertEqual(f.phone(dict(op="list"))["rows"][0]["source"],"confirmed")

    def test_previous_conflict_downgrade_and_replacement(self):
        f = self.f
        f.change("add",text="May enjoy coffee",category="inference")
        data = f.store.raw()
        data["items"]["2"]["source"] = "confirmed"
        f.store.path.write_text(json.dumps(data))
        self.hidden()
        f.change("add",text="Coffee in May",category="knowledge",replace="2")
        self.hidden()
        f.change("legacy")
        self.assertEqual(f.store.load()["items"]["3"]["source"],"inferred")
        f.change("enable")
        self.hidden()
        f.change("confirm",id="3")
        self.assertEqual(f.rows()[0]["category"], "knowledge")

    def test_revoke_during_approval_and_edit(self):
        f = self.f
        f.grant("history",["read"])
        f.chat("Remember that I prefer coffee.")
        original = memory.review
        def revoke(*args):
            f.grant("memory", [])
            return original(*args)
        for op in ("approve","edit"):
            f.grant("memory",["read","write"])
            state = f.phone(dict(op="list"))
            data = dict(op=op,id=state["rows"][0]["id"],text="Coffee",category="preference",
                        confirm=op,rev=state["rev"],grant=state["grant"])
            with patch.object(memory,"review",side_effect=revoke), self.assertRaises(Rejected):
                f.phone(data)
            self.assertEqual(f.store.raw()["revision"],state["rev"])
            if op=="approve":
                f.change("approve",id=data["id"],text="Coffee",category="preference")

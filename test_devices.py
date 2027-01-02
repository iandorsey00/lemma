"""Disposable accounts. Browser protocol signatures are covered separately."""
import json
import secrets
import subprocess
import sys
import os
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import history
import remote_service
import test_advanced_memory
import test_release_management
import web_release
from remote_chat import Rejected
from remote_settings import manage
from trusted import Registry


class Devices(unittest.TestCase):
    def setUp(self):
        self.case = test_advanced_memory.Review()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.db = self.case.registry
        self.worker = self.case.worker
        self.first = self.db.check("fixture")
        with self.db.locked(True) as state:
            # Real pre-multi-device shape.
            state["browser"].pop("name")
            state["browser"].pop("last")
            state.pop("devices",None)
        self.case.grant("history",["read","write"])
        code = manage(self.db,dict(action="invite",name="笔记本"))["code"]
        self.request("second","/pair",code=code)
        self.second = self.db.check("second")

    def request(self,key,path,**body):
        return self.worker.signed(path,json.dumps(body).encode(),key,"sig",self.worker.challenge()["nonce"])

    def change(self,gen,action,**body):
        current=manage(self.db,dict(action="status",generation=gen))
        return manage(self.db,dict(action=action,generation=gen,revision=current["revision"],**body))

    def test_migration_replay_expiry_revoke(self):
        self.assertEqual(Registry(self.db.root).check("fixture"),self.first)
        one=self.request("fixture","/resume",device=True)
        self.assertEqual(one["history"],["read","write"])
        self.assertNotIn("history",self.request("second","/resume"))
        self.assertNotIn("key",json.dumps(self.change(self.first,"status")))
        self.assertTrue(self.change(self.first,"status")["devices"][0]["last"])
        with self.assertRaises(Rejected):
            self.request("second","/pair",code=self.db.invite())
        self.change(self.second,"rename",name="Notebook")
        self.assertEqual(self.request("second","/resume",device=True)["device"],"Notebook")
        with self.db.locked(True) as data:
            data["browser"]["until"]=time.time()-1
        with self.assertRaises(Rejected):
            self.request("fixture","/resume")
        self.request("second","/resume")
        code=self.db.invite()
        manage(self.db,dict(action="revokeAll"))
        for key in ("second","fixture"):
            with self.assertRaises(Rejected):
                self.request(key,"/resume")
        with self.assertRaises(Rejected):
            self.db.enroll(code,"third")

    def test_message_isolation_and_independent_revocation(self):
        self.change(self.second,"history",history=["read","write"])
        cid=self.request("fixture","/history",op="create",source="",token=secrets.token_hex(16))["id"]
        def send(key):
            try:
                self.request(key,"/history",op="send",text="Sample",id=cid,rev=1,token=secrets.token_hex(16))
                return True
            except (Rejected,ValueError):
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(send,("fixture","second"))),1)
        for _ in range(100):
            row=self.request("fixture","/history",op="read",id=cid)
            if row["turns"][0]["status"]!="generating":
                break
            time.sleep(.02)
        self.assertEqual(len(row["turns"]),1)
        self.assertEqual(row["turns"][0]["status"],"completed")
        self.request("second","/end")
        self.assertEqual(self.request("fixture","/history",op="read",id=cid)["id"],cid)
        with self.assertRaises(Rejected):
            self.request("second","/history",op="read",id=cid)

    def test_same_job_id_cannot_cross_devices(self):
        gate=threading.Barrier(3)
        release=threading.Event()
        def fake(scope,root,mode,stamp,q,turns,plan,emit,cancelled):
            emit(q)
            gate.wait(timeout=5)
            release.wait(5)
            return q,[]
        token=secrets.token_hex(16)
        with patch.object(history,"respond",side_effect=fake):
            try:
                for key in ("fixture","second"):
                    self.request(key,"/live",op="start",token=token,text=key)
                gate.wait(timeout=5)
                for key in ("fixture","second"):
                    self.assertEqual(self.request(key,"/live",op="poll",token=token)["answer"], key)
                self.change(self.first,"access",access=[])
                with self.assertRaises(Rejected):
                    self.request("fixture","/live",op="poll",token=token)
                self.change(self.first,"revoke")
                self.assertEqual(self.request("second","/live",op="poll",token=token)["answer"],"second")
            finally:
                release.set()
                self.db.revoke()

    def test_stale_memory_edit_after_revocation(self):
        self.case.change("enable")
        self.case.change("add",category="knowledge",text="Garden")
        for gen in (self.first,self.second):
            self.change(gen,"access",access=["memories"])
            self.change(gen,"memory",memory=["read","write"])
        data=self.request("second","/memory",op="list")
        edit=dict(op="edit",confirm="edit",rev=data["rev"],grant=data["grant"],id="2",text="Flower")
        self.change(self.second,"memory",memory=[])
        for key in ("fixture","second"):
            with self.assertRaises(Rejected):
                self.request(key,"/memory",**edit)
        self.assertEqual(self.request("fixture","/memory",op="list")["rows"][0]["text"],"Garden")

    def test_legacy_unpaired_controller_contract(self):
        root=self.case.root/"Library/Application Support/Lemma/Remote"
        (root/"app").mkdir(parents=True)
        root.chmod(0o700)
        (root/"app/VERSION").write_text("v0.8.0")
        reply=subprocess.check_output([sys.executable,"-IB",web_release.ROOT/"remote_settings.py"],
            env=dict(os.environ,HOME=str(self.case.root)),input=b'{"action":"status"}')
        self.assertEqual(reply.strip(),b'{"paired": false}')

    def test_bounded_registry(self):
        for n in range(6):
            self.db.enroll(self.db.invite(),str(n))
        with self.assertRaises(ValueError):
            self.db.invite()
        self.assertEqual(len(self.change(self.second,"status")["devices"]),8)


class Updates(unittest.TestCase):
    def test_permissions_are_per_device_and_rechecked(self):
        case=test_release_management.Account()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.allow()
        peer=case.db.enroll(case.db.invite("Notebook"),"other")
        def peer_send(path,**body):
            return case.worker.signed(path,json.dumps(body).encode(),"other","sig",case.worker.challenge()["nonce"])
        with self.assertRaises(Rejected):
            peer_send("/software")
        self.assertEqual(case.send("/software")["channel"],"stable")
        with patch("remote_settings.recovery_ready",return_value=True):
            manage(case.db,dict(action="updates",generation=peer["generation"],revision="",limit="rc"))
        peer_send("/channel",channel="rc")
        self.assertEqual(case.send("/software")["channel"],"stable")
        body=case.offer()
        with self.assertRaises(ValueError):
            peer_send("/install",**body)
        peer_send("/end")
        case.send("/install",**body)
        self.assertEqual(web_release.read(web_release.JOB)["generation"],case.db.check("key"))

    def test_refresh_is_local_and_rerunnable(self):
        case=test_release_management.Account()
        case.setUp()
        self.addCleanup(case.doCleanups)
        target=case.data/"Recovery"
        for base in (target,case.app):
            (base/"scripts").mkdir(parents=True)
            (base/"scripts/updater.py").write_text("fixture")
            (base/"web_release.py").write_text(base.name)
        with patch.multiple(remote_service,ROOT=case.app,DATA=case.data):
            for _ in range(2):
                remote_service.refresh_recovery()
            self.assertEqual((target/"web_release.py").read_text(),"app")
            web_release.JOB.touch()
            with self.assertRaises(ValueError):
                remote_service.refresh_recovery()

    def test_planned_legacy_restore_requires_safe_registry_at_each_boundary(self):
        case = test_release_management.Account()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.allow()
        current, target = "v0.11.0-rc.1", "v0.7.3"
        (case.app/"VERSION").write_text(current)
        (case.app/"web_release.py").write_text("current")
        case.live(current)
        backup = case.data/"previous-test/app"
        backup.mkdir(parents=True)
        (backup/"VERSION").write_text(target)
        web_release.write(web_release.STATE, dict(previous=dict(
            version=target, slot="previous-test", digest=web_release.digest(backup))))

        def blocked(reason):
            status = case.send("/software")
            self.assertIsNone(status["previous"])
            self.assertEqual(status["restoreIssue"], reason)
            with self.assertRaises(Rejected):
                case.send("/restore")

        blocked("supervisor")
        agent = case.data/"Recovery/web_release.py"
        agent.parent.mkdir()
        agent.write_text("current")
        peer = case.db.enroll(case.db.invite("Tablet"), "other")
        blocked("devices")
        case.db.revoke(peer["generation"])
        primary = case.db.check("key")
        case.db.set_access(primary, ["memories"])
        blocked("devices")
        case.db.set_access(primary, [])
        offer = case.send("/restore")["confirmation"]
        code = case.db.invite("Tablet")
        with self.assertRaises(Rejected):
            case.send("/install", **offer)
        self.assertFalse(web_release.JOB.exists())
        blocked("devices")
        case.db.revoke(case.db.enroll(code, "other")["generation"])
        case.send("/install", **case.send("/restore")["confirmation"])
        # A change after confirmation and before the exchange must also stop it.
        case.db.invite("Tablet")
        with patch.object(web_release, "exchange") as swap:
            web_release.supervise()
            swap.assert_not_called()
        self.assertEqual(web_release.installed(case.data), current)
        self.assertEqual(case.send("/software")["phase"], "failed")
        self.assertEqual(case.db.check("key"), primary)

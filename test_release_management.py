"""Every installation and recovery below uses a disposable per-test account."""
from contextlib import ExitStack
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import remote_service
from scripts import updater
from scripts.fixtures import web_release_071 as legacy
from trusted import Trusted, Registry, Rejected
import web_release as web


def refs(*names):
    return "".join("abc\trefs/tags/" + name + "\n" for name in names).encode()


class Channels(unittest.TestCase):
    def test_order(self):
        order = ["v0.7.3", "v0.8.0-dev.1", "v0.8.0-rc.1", "v0.8.0-rc.2",
                 "v0.8.0-rc.10", "v0.8.0", "v0.8.1"]
        self.assertEqual(sorted(reversed(order), key=updater.web_version), order)
        for invalid in ["v0.8.0-beta.1", "v0.8.0-rc.01", "v1.2.3-", "main", "v1.2.3+test"]:
            with self.assertRaises(ValueError):
                updater.web_version(invalid)
        tags = refs(*order[:5], "v0.9.0-dev.5")
        self.assertEqual(legacy.updater.newest(tags, "v0.7.1"), "v0.7.3")
        self.assertEqual(updater.latest_web(tags, "v0.7.1", "stable"), "v0.7.3")
        self.assertEqual(updater.latest_web(tags, "v0.7.1", "rc"), "v0.8.0-rc.10")
        self.assertEqual(updater.latest_web(tags, "v0.7.1", "dev"), "v0.9.0-dev.5")
        self.assertEqual(updater.latest_web(refs("v0.8.0"), "v0.8.0-rc.1", "rc"), "v0.8.0")


class Account(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.enter = stack.enter_context
        self.root = Path(self.enter(tempfile.TemporaryDirectory())).resolve()
        self.data = self.root / "Remote"
        self.data.mkdir(mode=0o700)
        (self.data / "jobs").mkdir()
        self.app = self.data / "app"
        self.app.mkdir()
        (self.app / "VERSION").write_text("v0.7.3")
        (self.app / "release.pub").write_text("fixture")
        self.enter(patch.multiple(web, DATA=self.data, JOB=self.data/"jobs/current",
                                  STATE=self.data/"release-state"))
        self.enter(patch.object(web, "desktop", return_value="0.7.2"))
        self.enter(patch.object(remote_service, "recovery_agent"))
        self.db = Registry(self.data)
        self.enter(patch.object(remote_service, "DB", self.db))
        self.enter(patch("trusted.verify"))
        self.db.enroll(self.db.invite(), "key")
        self.worker = Trusted("demo", "https://fixture.invalid", "Demo", Mock(), self.db)
        self.live("v0.7.3")

    def live(self, version):
        web.write(self.data / "health", dict(started=time.time(), time=time.time(), version=version))

    def send(self, path, **body):
        nonce = self.worker.challenge()["nonce"]
        return self.worker.signed(path, json.dumps(body).encode(), "key", "signature", nonce)

    def allow(self):
        with patch("builtins.print"):
            remote_service.update_permission("rc")

    def offer(self):
        with patch.object(updater, "run", return_value=refs("v0.8.0")), patch.object(
            web, "checkout", return_value=dict(version="v0.8.0", commit="a"*40)
        ):
            return self.send("/updates")["confirmation"]

    def queue(self):
        self.allow()
        self.send("/install", **self.offer())

    def candidate(self, job, saved, progress):
        dest = self.data / "previous-test/app"
        dest.parent.mkdir()
        shutil.copytree(self.app, dest)
        (dest / "VERSION").write_text(job["release"]["version"])
        return dest

    def test_quarantine_failed_recovery(self):
        self.queue()
        exchange = web.exchange

        def fail_rollback(backup):
            if web.installed(self.data) != "v0.7.3":
                raise OSError
            exchange(backup)

        with patch.object(web, "prepare", self.candidate), patch.object(
                web, "wait_for_health", return_value=False), patch.object(
                web, "exchange", side_effect=fail_rollback):
            web.supervise()
        self.assertFalse(web.JOB.exists())
        self.assertTrue(self.send("/software")["blocked"])
        with self.assertRaises(ValueError):
            self.offer()
        web.supervise()
        self.assertEqual(web.read(web.STATE)["phase"], "failed")

    def test_lost_backup_after_restart(self):
        self.queue()
        with patch.object(web, "prepare", self.candidate), patch.object(
                web, "wait_for_health", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            web.supervise()
        shutil.rmtree(self.data / "previous-test")
        self.live("v0.7.3")
        with patch.object(web, "HEALTH_TIMEOUT", 0):
            web.supervise()
        self.assertTrue(self.send("/software")["blocked"])
        self.assertFalse(web.JOB.exists())

    def test_dependency_compiler_tests_packaging_and_self_test(self):
        for failure in ("missing", "compiler", "tests", "package", "self-test"):
            self.queue()
            info = web.read(web.JOB)["release"]

            def run(args, **kwargs):
                if failure == "missing":
                    raise FileNotFoundError
                if (failure == "compiler" or args[-1] == "self-test" or
                        failure == "tests" and args[-1] == "unittest"):
                    raise subprocess.CalledProcessError(1, args)

            def package(repo, destination, *args):
                if failure == "package":
                    raise ValueError
                destination.mkdir()

            with patch.object(web, "checkout", return_value=info), patch.object(
                    subprocess, "run", run), patch.object(web, "package", package):
                web.supervise()
            self.assertEqual(web.installed(self.data), "v0.7.3")
            self.assertEqual(web.read(web.STATE)["error"],
                             "building" if failure in ("missing", "compiler") else "testing")

    def test_preflight_failures_never_replace(self):
        for free, error in [(0, AssertionError), (4*1024**3, TimeoutError), (4*1024**3, OSError)]:
            self.queue()
            with patch.object(shutil, "disk_usage", return_value=Mock(free=free)), patch.object(
                    web, "checkout", side_effect=error) as fetch:
                web.supervise()
            self.assertEqual(fetch.called, bool(free))
            self.assertEqual(web.installed(self.data), "v0.7.3")
            self.assertEqual(web.read(web.STATE)["phase"], "failed")
            self.assertFalse(web.JOB.exists())

    def test_interrupted_fetch_is_not_retried(self):
        self.queue()
        with patch.object(web, "prepare", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            web.supervise()
        with patch.object(web, "prepare") as build:
            web.supervise()
            build.assert_not_called()
        self.assertEqual(web.read(web.STATE)["error"], "fetching")

    def test_permissions(self):
        with self.assertRaises(Rejected):
            self.send("/updates")
        self.allow()
        self.assertEqual(self.send("/software")["channel"], "stable")
        with self.assertRaises(Rejected):
            self.send("/channel", channel="dev")
        self.assertEqual(self.send("/channel", channel="rc")["channel"], "rc")
        other = self.root / "Other"
        other.mkdir(mode=0o700)
        db = Registry(other)
        db.enroll(db.invite(), "key")
        with self.assertRaises(PermissionError):
            web.Offer().request(db, db.check("key"), "/software", {})
        self.assertNotIn("updates", web.read(db.path)["browser"])
        self.db.enroll(self.db.invite(), "key")
        with self.assertRaises(Rejected):
            self.send("/software")

    def test_confirmation(self):
        self.allow()
        for field in ("commit", "confirm", "target", "action", "url", "command", "token"):
            body = self.offer()
            with self.assertRaises(ValueError):
                self.send("/install", **{**body, field: "changed"})
            with self.assertRaises(ValueError):
                self.send("/install", **body)
        with patch("time.monotonic", return_value=1) as clock:
            body = self.offer()
            clock.return_value = 182
            with self.assertRaises(ValueError):
                self.send("/install", **body)
        body = self.offer()
        self.send("/cancel")
        with self.assertRaises(ValueError):
            self.send("/install", **body)
        with web.lock(self.data / ".update-lock"), self.assertRaises(BlockingIOError):
            self.send("/updates")
        body = self.offer()
        self.send("/install", **body)
        with self.assertRaises(ValueError):
            self.send("/install", **body)
        with self.assertRaises(ValueError):
            self.send("/updates")

    def test_revocation_before_swap(self):
        self.queue()
        with patch("builtins.print"):
            remote_service.update_permission("off")
        with patch.object(web, "prepare", self.candidate):
            web.supervise()
        self.assertEqual(web.installed(self.data), "v0.7.3")
        self.assertEqual(web.read(web.STATE)["phase"], "failed")

    def test_failed_health_and_recovery(self):
        self.queue()
        with patch.object(web, "prepare", self.candidate), patch.object(
            web, "wait_for_health", side_effect=[False, True]
        ):
            web.supervise()
        self.assertEqual(web.installed(self.data), "v0.7.3")
        self.assertEqual(web.read(web.STATE)["phase"], "restored")

        self.db.revoke()
        events = [json.loads(line) for line in (self.data / "release-events").read_text().splitlines()]
        self.assertEqual([e["event"] for e in events], ["restored", "automatic-rollback", "browser-revoked"])
        self.assertTrue(all(set(e) == {"time", "event", "version"} for e in events))

    def test_recovery_ignores_broken_candidate_version(self):
        self.queue()
        with patch.object(web, "prepare", self.candidate), patch.object(
            web, "wait_for_health", side_effect=KeyboardInterrupt
        ), self.assertRaises(KeyboardInterrupt):
            web.supervise()
        (self.app / "VERSION").write_text("unreadable")
        with patch.object(web, "wait_for_health", return_value=True):
            web.supervise()
        self.assertEqual(web.installed(self.data), "v0.7.3")
        self.assertEqual(web.read(web.STATE)["phase"], "restored")

    def test_restart_after_exchange_and_manual_restore(self):
        self.queue()
        with patch.object(web, "prepare", self.candidate), patch.object(
            web, "wait_for_health", side_effect=KeyboardInterrupt
        ), self.assertRaises(KeyboardInterrupt):
            web.supervise()
        self.live("v0.8.0")
        web.supervise()
        self.assertEqual(self.send("/software")["previous"], "v0.7.3")
        self.send("/install", **self.send("/restore")["confirmation"])
        with patch.object(web, "wait_for_health", return_value=True):
            web.supervise()
        self.assertEqual(web.installed(self.data), "v0.7.3")

    def test_interrupted_download_and_build(self):
        for phase in ("verifying", "building", "testing"):
            self.queue()
            web.write(web.JOB, dict(web.read(web.JOB), phase=phase))
            web.supervise()
            self.assertEqual(web.read(web.STATE)["phase"], "failed")
            self.assertEqual(web.installed(self.data), "v0.7.3")
        self.queue()
        with patch.object(web, "checkout", return_value=web.read(web.JOB)["release"]), patch.object(
            web, "build", side_effect=OSError
        ):
            web.supervise()
        self.assertEqual(web.installed(self.data), "v0.7.3")
        self.assertFalse(web.JOB.exists())

    @unittest.skipUnless(Path("/usr/bin/ssh-keygen").exists(), "requires OpenSSH")
    def test_historical_signed_sequence(self):
        # The transport supplies synthetic signed tag objects. Run real SSH
        # validation, candidate packaging, isolated self-tests and directory swaps.
        key = self.root / "ephemeral"
        for path in (key, self.root / "wrong"):
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", path],
                           check=True)
        pin = key.with_suffix(".pub").read_bytes()
        (self.app / "release.pub").write_bytes(pin)
        (self.app / "VERSION").write_text("v0.7.1")
        (self.data / "Documents").mkdir()
        marker = self.data / "Documents/sample.md"
        marker.write_text("Fictional marker")
        registry = self.db.path.read_bytes()
        self.enter(patch.object(legacy, "DATA", self.data))
        self.enter(patch.object(shutil, "disk_usage", return_value=Mock(free=4*1024**3)))
        original_run = subprocess.run
        original_git = updater.run
        candidate = {}

        def transport(*args, cwd, **kwargs):
            if args[0] != updater.GIT:
                return original_git(*args, cwd=cwd, **kwargs)
            command = args[1]
            if command == "ls-remote":
                return refs(candidate["tag"])
            if command == "init":
                args[-1].mkdir()
            elif command == "fetch":
                self.assertIn(updater.REMOTE, args)
            elif command == "cat-file":
                return candidate["raw"]
            elif command == "checkout":
                self.assertEqual(args[-1], candidate["commit"])
                files = [name + ".py" for name in web.modules(web.ROOT)]
                for relative in [*files, *web.ASSETS, "web_modules.txt"]:
                    dest = cwd / relative
                    dest.parent.mkdir(exist_ok=True, parents=True)
                    shutil.copyfile(web.ROOT / relative, dest)
                (cwd / "macOS").mkdir()
                base = candidate["tag"].partition("-")[0]
                (cwd / "macOS/Info.plist").write_bytes(plistlib.dumps(dict(
                    CFBundleIdentifier="local.intelligence.desktop", CFBundleShortVersionString=base[1:])))
                (cwd / "release-manifest.txt").write_text(json.dumps(dict(
                    version=candidate["tag"], schema=1,
                    components=["web", "worker"], en="Sample", zh="示例")))
            else:
                self.fail(command)
            return b""

        def tools(args, **kwargs):
            if args[0] == "/usr/bin/xcrun":
                (kwargs["cwd"] / "verify-browser").write_bytes(b"fixture")
                return
            if args[-1] == "unittest":
                return  # Avoid recursively running this test inside itself.
            return original_run(args, **kwargs)

        self.enter(patch.object(updater, "run", transport))
        self.enter(patch.object(legacy.updater, "run", transport))
        self.enter(patch.object(subprocess, "run", tools))
        self.enter(patch.object(web, "wait_for_health", return_value=True))
        for i, tag in enumerate(("v0.7.3", "v0.8.0-rc.1", "v0.8.0"), 1):
            commit = str(i) * 40
            text = f"object {commit}\ntype commit\ntag {tag}\ntagger Demo <test@invalid> 0 +0000\n\nFixture\n".encode()
            signature = original_git("/usr/bin/ssh-keygen", "-Y", "sign", "-n", "git", "-f", key,
                                     cwd=self.root, data=text)
            candidate.update(tag=tag, commit=commit, raw=text + signature)
            with self.assertRaises(subprocess.CalledProcessError):
                updater.authenticate(text + signature, tag, self.root/"wrong.pub", self.root, web=True)
            with self.assertRaises(subprocess.CalledProcessError):
                updater.authenticate(text.replace(b"Fixture", b"Changed") + signature,
                                     tag, self.app/"release.pub", self.root, web=True)
            with self.assertRaises(ValueError):
                updater.authenticate(text, tag, self.app/"release.pub", self.root, web=True)
            if i == 1:
                offer = legacy.Offer()
                info = offer.check("demo")
                offer.install("demo", dict(confirm=tag, token=info["token"]), lambda: True)
                self.assertEqual(self.db.path.read_bytes(), registry)
                self.allow()
                self.send("/channel", channel="rc")
                registry = self.db.path.read_bytes()
            else:
                body = self.send("/updates")["confirmation"]
                self.send("/install", **body)
                web.supervise()
            self.assertEqual(web.installed(self.data), tag)
            self.assertEqual(self.db.path.read_bytes(), registry)
            self.assertEqual((self.app / "release.pub").read_bytes(), pin)
            self.assertEqual(marker.read_text(), "Fictional marker")
            self.live(tag)

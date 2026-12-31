"""Run only from the offline wizard, in a full clone. No live host operations."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import remote_service
import test_release_management as fixtures
from scripts.fixtures import web_release_071 as legacy
from scripts import updater
import web_release as web

LEGACY = "342da1b7ff37b76c7bc63ba814ef500157e5083d"
BASE = "46e0ba9a9db69f05a6e69171bc03fe50a3e8402c"
BOOT = "08a682e4c47ed8fd055b5981cba7bf962bd803c6"
RC = "1b264a03cade16e3d8409d12959e80cc5c75458a"


provision_agent = remote_service.recovery_agent


class Journey(fixtures.Account):
    def runTest(self):
        root, repo = self.root, self.root / "fixture.git"
        env = dict(PATH=os.environ["PATH"], HOME=str(root), GIT_CONFIG_NOSYSTEM="1",
                   GIT_ALLOW_PROTOCOL="file", GIT_AUTHOR_NAME="Fixture", GIT_COMMITTER_NAME="Fixture",
                   GIT_AUTHOR_EMAIL="fixture@invalid", GIT_COMMITTER_EMAIL="fixture@invalid")

        def git(*args, cwd=repo, data=b""):
            return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", *args],
                                           env=env, cwd=cwd, input=data).decode().strip()

        git("init", "--bare", "-q", repo, cwd=root)
        git("fetch", "-q", "--no-tags", ROOT, RC + ":refs/heads/candidate")
        # Create the stable promotion in the isolated repository's temporary index.
        git("read-tree", RC)
        manifest = json.loads(git("show", RC + ":release-manifest.txt"))
        manifest.update(version="v0.8.0", en="Stable fixture", zh="稳定版测试")
        blob = git("hash-object", "-w", "--stdin", data=json.dumps(manifest).encode())
        git("update-index", "--cacheinfo", "100644", blob, "release-manifest.txt")
        stable = git("commit-tree", git("write-tree"), "-p", RC, "-m", "Fixture promotion")
        git("update-ref", "refs/heads/stable", stable)
        subprocess.run(["/usr/bin/ssh-keygen", "-qt", "ed25519", "-N", "", "-f", "test"],
                       cwd=root, check=True, env=env)
        pin = (root/"test.pub").read_bytes()
        real_pin = subprocess.check_output([ROOT/"setup-release-authority.sh", "--check-pin",
                                           root/"test.pub"], cwd=root, env=env)
        self.assertTrue(real_pin.startswith(b"SHA256:"))
        checkout = root/"historical"
        git("clone", "--quiet", "--no-checkout", "--no-local", repo, checkout, cwd=root)
        git("checkout", "--quiet", "--detach", LEGACY, cwd=checkout)
        self.app.rename(root/"initial-placeholder")
        legacy.package(checkout, self.app, root/"test.pub", root/"test.pub")
        subprocess.run([sys.executable, "-IB", "remote_service.py", "self-test"],
                       cwd=self.app, env=env, check=True)
        self.assertEqual(legacy.installed(self.data), "v0.7.1")
        self.enter(patch.object(legacy, "DATA", self.data))
        real = subprocess.run

        def commands(args, **kwargs):
            if args[0] == updater.GIT:
                kwargs["env"]["GIT_ALLOW_PROTOCOL"] = "file"
                args = [repo if arg == updater.REMOTE else arg for arg in args]
            if args[0] == "/usr/bin/xcrun" and sys.platform != "darwin":
                (kwargs["cwd"]/"verify-browser").write_bytes(b"fixture")
                return
            result = real(args, **kwargs)
            if args[-1] == "self-test":
                self.live(web.installed(self.data))
            return result

        self.enter(patch.object(subprocess, "run", commands))
        markers = [root/".config/local-intelligence/memory-personal.json", root/"conversation",
                   root/"Other/Remote/app/VERSION", self.data/"Documents/sample.md"]
        for f in markers:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("fictional " + f.name)
        trust = self.db.path.read_bytes()
        for tag, sha in [("v0.7.3", BOOT), ("v0.8.0-rc.1", RC), ("v0.8.0", stable)]:
            real(["node", ROOT/"deployment/publish-fixture.mjs", BASE, sha, tag],
                 cwd=root, env=env, check=True)
            self.assertFalse(web.JOB.exists())
            if sha == BOOT:
                offer = legacy.Offer()
                info = offer.check("demo")
                self.assertEqual(info["latest"], tag)
                offer.install("demo", dict(confirm=tag, token=info["token"]), lambda: True)
                self.assertEqual(self.db.path.read_bytes(), trust)
                # Write real recovery copy and plist. Never call launchctl.
                with patch.multiple(remote_service, DATA=self.data, ROOT=self.app,
                                    PLIST=root/"agent.plist"), patch.object(remote_service, "ctl"):
                    provision_agent()
                    self.allow()
                path = self.data/"Recovery/web_release.py"
                spec = importlib.util.spec_from_file_location("recovery", path)
                recovery = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(recovery)
                recovery.DATA, recovery.JOB, recovery.STATE = self.data, web.JOB, web.STATE
                self.assertEqual(self.send("/channel", channel="rc")["channel"], "rc")
                trust = self.db.path.read_bytes()
            else:
                confirmation = self.send("/updates")["confirmation"]
                self.assertEqual(confirmation["commit"], sha)
                self.send("/install", **confirmation)
                self.assertTrue(self.send("/software")["busy"])
                # No browser active during installation. Simulate only the worker heartbeat.
                def ready(version, since):
                    self.assertEqual(web.installed(self.data), version)
                    self.assertEqual(web.read(web.JOB)["phase"], "checking_health")
                    self.live(version)
                    return recovery.healthy(version, since)
                with patch.object(recovery, "wait_for_health", ready):
                    recovery.supervise()
                self.assertEqual(self.send("/software")["phase"], "completed")
                self.assertEqual(self.send("/software")["running"], tag)
            self.live(tag)
            self.assertEqual(web.installed(self.data), tag)
            self.assertEqual(self.db.path.read_bytes(), trust)
            self.assertEqual((self.app/"release.pub").read_bytes(), pin)
            self.assertFalse(self.send("/resume").get("access"))
            for f in markers:
                self.assertEqual(f.read_text(), "fictional " + f.name)
            print("Installed and checked", tag, flush=True)


if __name__ == "__main__":
    result = unittest.TextTestRunner().run(Journey())
    sys.exit(not result.wasSuccessful())

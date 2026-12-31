import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from deployment.snapshot import snapshot, REMOTE, CONFIG, SIGNER


class OfflineRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root/"home"
        self.backup = self.root/"backup"
        self.staged = self.root/"staged"
        for path in [REMOTE/"app/VERSION", REMOTE/"Recovery/web_release.py", REMOTE/"Documents/example",
                     CONFIG/"memory-personal.json", CONFIG/"settings/logo.png", REMOTE/"trust.json",
                     SIGNER/"history.json", SIGNER/"release", SIGNER/"app.pem"]:
            f = self.home/path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("fixture")
        (self.home/SIGNER/"authority.json").write_text(json.dumps(dict.fromkeys(
            "origin login appId installationId signingKey appKey pin".split(), "fixture")))

    def test_separate_archives_and_suspended_restore(self):
        for scope in ("account", "signer"):
            copy = self.root/scope
            target = self.root/(scope+"-restore")
            snapshot("backup", scope, self.home, copy)
            snapshot("restore", scope, copy, target)
            self.assertFalse((target/SIGNER/"release").exists())
            self.assertFalse((target/SIGNER/"app.pem").exists())
            self.assertFalse((target/REMOTE/"trust.json").exists())
            self.assertEqual((target/SIGNER/"SUSPENDED").exists(), scope == "signer")
            self.assertEqual((target/SIGNER/"history.json").exists(), scope == "signer")
            for item in (CONFIG/"memory-personal.json", REMOTE/"Documents/example",
                         REMOTE/"Recovery/web_release.py", REMOTE/"app/VERSION"):
                self.assertEqual((target/item).exists(), scope == "account")
            with self.assertRaises(ValueError):
                snapshot("restore", scope, copy, target)

    def test_reject_links_key_material_and_corruption(self):
        f = self.home/REMOTE/"Documents/extra"
        f.symlink_to(self.home/SIGNER/"release")
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.root/"linked")
        f.unlink()
        f.write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
        with self.assertRaises(ValueError):
            snapshot("backup", "account", self.home, self.root/"secret")
        f.unlink()
        snapshot("backup", "account", self.home, self.backup)
        (self.backup/REMOTE/"app/VERSION").write_text("changed")
        with self.assertRaises(ValueError):
            snapshot("restore", "account", self.backup, self.staged)
        self.assertFalse((self.staged/"verified").exists())

    def test_wizard_guards(self):
        subprocess.run(["sh", "-n", "setup-release-authority.sh"], check=True)
        for option in ("--install", "--enroll", "--practice", "--start", "--suspend", "--uninstall"):
            result = subprocess.run(["sh", "setup-release-authority.sh", option], capture_output=True)
            self.assertNotEqual(result.returncode, 0)

"""Exercise both sides of the 0.7.1 to 0.8.0 transition without Git history."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.fixtures import web_release_071
import web_release


class WebPackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.key = self.root / "key"
        self.key.write_bytes(b"fixture")
        self.app = self.root / "app"
        self.app.mkdir()
        (self.app / "VERSION").write_text("v0.7.1")
        self.candidate = self.root / "candidate"

    def check(self):
        subprocess.run([sys.executable, "-IB", "remote_service.py", "self-test"],
                       env={"HOME": str(self.root)}, cwd=self.candidate, check=True, timeout=20)

    def test_deployed_packager_upgrades_directly(self):
        web_release_071.package(web_release.ROOT, self.candidate, self.key, self.key)
        self.assertFalse((self.candidate / "remote_context.py").exists())
        self.assertFalse((self.candidate / "web_modules.txt").exists())
        self.check()
        web_release.swap(self.root, self.candidate, "v0.7.1", lambda: True)
        self.assertEqual(web_release.installed(self.root), web_release.release(web_release.ROOT))
        self.assertEqual(next(self.root.glob("previous-*/app/VERSION")).read_text(), "v0.7.1")
        self.assertEqual((self.app / "release.pub").read_bytes(), self.key.read_bytes())

    def candidate_repo(self):
        repo = self.root / "repo"
        for relative in [*web_release.ASSETS, "macOS/Info.plist", "web_modules.txt",
                         *(name + ".py" for name in web_release.modules(web_release.ROOT))]:
            dest = repo / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(web_release.ROOT / relative, dest)
        return repo

    def test_bootstrap_packages_the_key_worker(self):
        # 0.7.3's fixed asset list still accepts declared Python modules.
        from unittest.mock import patch
        assets = tuple(a for a in web_release.ASSETS if a.startswith(("trusted_phone/", "scripts/", "personality")))
        with patch.object(web_release, "ASSETS", assets):
            web_release.package(web_release.ROOT, self.candidate, self.key, self.key)
        self.check()
        self.assertEqual((self.candidate/"pairing_worker.py").read_bytes(),
                         (web_release.ROOT/"pairing_worker.py").read_bytes())

    def test_candidate_declares_new_dependency(self):
        repo = self.candidate_repo()
        (repo / "new_module.py").write_text("VALUE = 1")
        (repo / "extra.py").write_text("raise AssertionError")
        (repo / "trusted_phone/extra.txt").write_text("exclude")
        with (repo / "remote_service.py").open("a") as file:
            file.write("\nimport new_module\n")
        with (repo / "web_modules.txt").open("a") as file:
            file.write("new_module\n")
        web_release.package(repo, self.candidate, self.key, self.key)
        self.assertFalse((self.candidate / "extra.py").exists())
        self.assertFalse((self.candidate / "trusted_phone/extra.txt").exists())
        self.check()

    def test_invalid_candidate_rejected(self):
        repo = self.candidate_repo()
        manifest = repo / "web_modules.txt"
        original = manifest.read_text()
        (repo / "linked.py").symlink_to(self.key)
        for i, name in enumerate(("../escape", "/absolute", "x.py", "test_bad", "remote_service",
                                  "linked", "missing", "UPPER", "nested/file")):
            manifest.write_text(original + name + "\n")
            with self.subTest(name=name), self.assertRaises(ValueError):
                web_release.package(repo, self.root / str(i), self.key, self.key)
        self.assertEqual(web_release.installed(self.root), "v0.7.1")

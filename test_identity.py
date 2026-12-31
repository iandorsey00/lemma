from pathlib import Path
import tempfile
import unittest

from identity import Identity, load_identity
from chat_contract import ChatEndpoint


class SettingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / ".config" / "local-intelligence"
        self.settings = self.root / "settings"
        self.file = self.settings / "personal.json"

    def test_missing_is_read_only(self):
        self.assertEqual(load_identity(self.root), Identity())
        self.assertFalse(self.root.exists())

    def setup_file(self):
        self.settings.mkdir(mode=0o700, parents=True)
        self.root.chmod(0o700)
        self.file.touch(mode=0o600)
        self.file.write_text('{"name":"小雨","personality":"concise"}', encoding="utf8")

    def test_isolation(self):
        self.setup_file()
        self.assertEqual(load_identity(self.root), Identity("小雨", "concise"))
        self.assertEqual(load_identity(self.root, "work"), Identity())
        self.assertEqual(load_identity(self.root.parent / "other"), Identity())
        with self.assertRaises(ValueError):
            load_identity(self.root, "../personal")

    def test_invalid_config(self):
        self.setup_file()
        for content in ('{"name":"A","name":"B"}', '{"name":"bad\\nname"}',
                        '{"name":null}', '{"personality":"custom"}', '[]',
                        '{"user":"other"}', ' '*1024+'{}', '{"host":"localhost"}'):
            self.file.write_text(content)
            with self.assertRaises(ValueError):
                load_identity(self.root)

    def test_private_files(self):
        self.setup_file()
        self.file.chmod(0o644)
        with self.assertRaises(PermissionError):
            load_identity(self.root)
        self.file.chmod(0o600)
        other = self.settings / "work.json"
        other.hardlink_to(self.file)
        with self.assertRaises(PermissionError):
            load_identity(self.root)
        other.unlink()
        other.symlink_to(self.file)
        with self.assertRaises(OSError):
            load_identity(self.root, "work")
        self.settings.chmod(0o755)
        with self.assertRaises(PermissionError):
            load_identity(self.root)

    def test_contract(self):
        calls = []
        endpoint = ChatEndpoint(lambda text: calls.append(text) or "ok")
        req = dict(action="chat", text="Hello")
        for field in ("user", "scope", "model", "path", "folder", "history", "system"):
            with self.assertRaises(ValueError):
                endpoint.handle({**req, field: "override"})
        for text in (" /remember hello", "", "猫"*334, None):
            with self.assertRaises(ValueError):
                endpoint.handle(dict(req, text=text))
        with self.assertRaises(ValueError):
            endpoint.handle(dict(req, action="add"))
        self.assertEqual(calls, [])
        self.assertEqual(endpoint.handle(req), {"answer": "ok"})
        self.assertEqual(calls, ["Hello"])

    def test_endpoint_bound_in_trusted_code(self):
        from unittest.mock import patch
        from chat_contract import local_chat
        from identity import ACTIVE_IDENTITY
        self.setup_file()
        with patch("conversation.PROFILE", self.root / "user-profile.md"):
            client = local_chat("personal")
            work = local_chat("work")
        with patch("local_intelligence.chat", return_value="OK") as chat:
            client.handle({"action": "chat", "text": "Hello"})
            system, payload = chat.call_args.args
            self.assertIn("小雨", system)
            self.assertEqual(payload, {"question": "Hello", "history": []})
            work.handle({"action": "chat", "text": "Hello"})
            self.assertNotIn("小雨", chat.call_args.args[0])
        self.assertEqual(ACTIVE_IDENTITY.get(), Identity())

    def test_two_homes(self):
        import json
        import os
        import subprocess
        import sys
        base = self.root.parent.parent
        folder = Path(__file__).resolve().parent

        def call(home, **fields):
            output = subprocess.run(
                [sys.executable, "-IBu", str(folder / "desktop.py")],
                env={**os.environ, "HOME": str(home)}, check=True, timeout=10,
                text=True, input=json.dumps(fields)+"\n", capture_output=True)
            return [item["text"] for item in json.loads(output.stdout)["memories"]]

        for name in ("Maple", "Willow"):
            home = base / name
            home.mkdir(mode=0o700)
            self.assertEqual(call(home, action="add", scope="personal",
                                  kind="fact", text=name), [name])
            settings = home / ".config/local-intelligence/settings"
            settings.mkdir(mode=0o700)
            config = settings / "personal.json"
            config.touch(mode=0o600)
            config.write_text(json.dumps({"name": name}))
        for name in ("Maple", "Willow"):
            home = base / name
            self.assertEqual(call(home, action="memories", scope="personal"), [name])
            self.assertEqual(call(home, action="memories", scope="work"), [])
            cli = subprocess.run(
                [sys.executable, "-B", str(folder / "local_intelligence.py"), "chat"],
                env={**os.environ, "HOME": str(home)}, check=True, timeout=10,
                text=True, input="/bye\n", capture_output=True)
            self.assertIn("I'm " + name + ".", cli.stdout)

    def test_linked_config_directory(self):
        from unittest.mock import patch
        from memory import Memory
        self.setup_file()
        parent = self.root.parent
        target = parent.rename(parent.with_name("other"))
        parent.symlink_to(target)
        with patch("conversation.PROFILE", self.root / "user-profile.md"):
            with self.assertRaises(OSError):
                Memory("personal").run("/remember", "stop")
        with self.assertRaises(OSError):
            load_identity(self.root)

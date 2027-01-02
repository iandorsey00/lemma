"""Distribution checks including the fixed historical asset set."""
from html import unescape
import os
from pathlib import Path
import tempfile
import unittest

import identity
from scripts.fixtures import web_release_071
import web_release

ROOT = Path(__file__).resolve().parent


class Distribution(unittest.TestCase):
    def test_example(self):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home).resolve()
            (folder/"settings").mkdir(mode=0o700)
            settings=folder/"settings/personal.json"
            settings.write_bytes((ROOT/"examples/instance.json").read_bytes())
            settings.chmod(0o600)
            self.assertEqual(identity.load_identity(folder).name,"Willow")

    def test_notices(self):
        names=("LICENSE","THIRD_PARTY_NOTICES.md")
        text="\n".join((ROOT/file).read_text() for file in names)
        self.assertIn("Copyright (c) 2026-2027 Ian Dorsey",text)
        for module in (web_release,web_release_071):
            with tempfile.TemporaryDirectory() as tmp:
                candidate=Path(tmp)/"stage"
                module.package(ROOT,candidate,ROOT/"LICENSE",ROOT/"LICENSE")
                for locale in ("","zh-Hans"):
                    page=(candidate/"trusted_phone"/locale/"index.html").read_text()
                    # Compare the actual displayed block, including whitespace and
                    # disclaimer. A match elsewhere in markup is insufficient.
                    self.assertEqual(page.count('id="licensing"'), 1)
                    block=page.split('id="licensing"',1)[1].split("<pre>",1)[1].split("</pre>",1)[0]
                    self.assertEqual(text, unescape(block))
                if module is web_release:
                    for name in names:
                        self.assertEqual((candidate/name).read_bytes(),(ROOT/name).read_bytes())
        if "LOCAL_INTELLIGENCE_BUILD_DIR" in os.environ:
            bundle=Path(os.environ["LOCAL_INTELLIGENCE_BUILD_DIR"])/"Lemma.app/Contents/Resources"
            for name in names:
                self.assertEqual((bundle/name).read_bytes(),(ROOT/name).read_bytes())

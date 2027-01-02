"""Disposable enforcement model. No GitHub writes, credentials or production refs."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from governance import protection, runtime_check, supervised

ROOT = Path(__file__).resolve().parent


def receive():
    # This hook exists only inside this test. Actor and CI inputs simulate
    # GitHub-managed evidence and must never be trusted on a real remote.
    from fnmatch import fnmatchcase
    policies = json.loads(Path("rules.json").read_text())
    for change in sys.stdin:
        old, new, ref = change.split()
        branch = ref.startswith("refs/heads/")
        new_ref = not old.strip("0")
        delete = not new.strip("0")
        for policy in policies:
            if policy["target"] != ("branch" if branch else "tag"):
                continue
            scope = policy["conditions"]["ref_name"]
            matches = lambda pattern: pattern == "~ALL" or fnmatchcase(ref, pattern)
            if not any(map(matches, scope["include"])) or any(map(matches, scope["exclude"])):
                continue
            if os.environ["FIXTURE_ACTOR"] == "owner" and policy["bypass_actors"]:
                continue
            for rule in policy["rules"]:
                kind = rule["type"]
                if kind == "deletion" and delete:
                    return 1
                if kind == "creation" and new_ref:
                    return 1
                if new_ref or delete:
                    continue
                if kind == "update":
                    return 1
                if kind == "non_fast_forward" and subprocess.call(
                        ["git", "merge-base", "--is-ancestor", old, new]):
                    return 1
                if kind == "pull_request" and os.environ["FIXTURE_PR"] != "yes":
                    return 1
                if kind == "required_status_checks" and os.environ["FIXTURE_CI"] != "green":
                    return 1
    return 0


class Gates(unittest.TestCase):
    def test_interpreter(self):
        runtime_check.check()

    def test_all_pages_and_missing_branch(self):
        pages = [[dict(name=f"scratch-{n}", protected=False) for n in range(100)],
                 [dict(name=n, protected=False) for n in ("main", "dev/instances", "codex/x/y")]]
        with patch.object(protection, "read", side_effect=pages), redirect_stdout(io.StringIO()) as log:
            protection.coverage()
        self.assertIn("proposed history guard 103 proposed PR gate 102", log.getvalue())
        with patch.object(protection, "read", return_value=[]), self.assertRaises(SystemExit):
            protection.coverage()

    def test_disposable_receive_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            server = root/"test.git"
            env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_ALLOW_PROTOCOL="file",
                       GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                       GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, env=env).decode().strip()
            git("init", "-q", "--bare", server)
            git("init", "-q")
            git("commit", "--allow-empty", "-qm", "first")
            first = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-qm", "second")
            second = git("rev-parse", "HEAD")
            (server/"rules.json").write_text(json.dumps(protection.preview()))
            hook = server/"hooks/pre-receive"
            hook.write_text('#!/bin/sh\nexec "$FIXTURE_PYTHON" -B "$FIXTURE_SCRIPT" --receive\n')
            hook.chmod(0o700)

            def push(ref, source, ok=False, actor="owner", pr="yes", ci="green"):
                result = subprocess.run(["git", "push", "-q", server, "+"+source+":"+ref],
                    cwd=root, capture_output=True, env=dict(env, FIXTURE_ACTOR=actor, FIXTURE_PR=pr,
                    FIXTURE_CI=ci, FIXTURE_PYTHON=sys.executable, FIXTURE_SCRIPT=str(Path(__file__).resolve())))
                self.assertEqual(result.returncode == 0, ok, (ref, result.stderr))
                if not ok:
                    self.assertIn(b"pre-receive hook declined", result.stderr)

            for name in ("main", "dev/instances", "release/future/deep", "unexpected"):
                ref = "refs/heads/"+name
                push(ref, first, actor="agent")
                push(ref, first, True)
                push(ref, second, pr="no")
                push(ref, second, ci="failed")
                push(ref, second, actor="agent")
                push(ref, second, True)
                push(ref, first)
                push(ref, "")
            for name in ("work/a", "codex/some/topic"):
                ref = "refs/heads/"+name
                push(ref, first, True, "agent", "no")
                push(ref, second, True, "agent", "no")
                push(ref, first)
                push(ref, "")
            for version in ("v4.5.6", "v4.5.7-rc.1"):
                ref = "refs/tags/"+version
                push(ref, first, actor="agent")
                push(ref, first, actor="actions")
                push(ref, first, True)
                push(ref, second)
                push(ref, "")

    def test_unauthorized_publication(self):
        if supervised.git(ROOT, "rev-parse", "--is-shallow-repository").strip() == b"true":
            self.skipTest("Full Git history required")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trial = supervised.Disposable(root)
            supervised.git(root, "init", "--bare", "-q", str(trial.origin))
            tag, other = trial.ids
            # The trusted signature alone cannot override the reviewed message.
            expected = supervised.inspect_source(trial.local, tag)
            with patch.object(supervised, "inspect_source", return_value=expected+" altered"):
                with self.assertRaises(ValueError):
                    trial.publish(tag, trial.ids[tag])
            wrong = root/"unrelated"
            subprocess.run(["ssh-keygen", "-qt", "ed25519", "-N", "", "-C", "test", "-f", wrong],
                           stdin=subprocess.DEVNULL, check=True)
            with self.assertRaises(subprocess.CalledProcessError):
                supervised.verify(trial.local, tag, trial.ids[tag], wrong.with_suffix(".pub"))
            with self.assertRaises(ValueError):
                trial.publish(tag, trial.ids[other])
            with self.assertRaises(ValueError):
                supervised.verify(trial.local, tag, supervised.RELEASES[tag][0], trial.pin)
            require_absent = supervised.git(trial.local, "ls-remote", "--tags", str(trial.origin))
            self.assertFalse(require_absent)
            trial.publish(tag, trial.ids[tag])
            with self.assertRaises(ValueError):
                trial.publish(tag, trial.ids[tag])
            with self.assertRaises(ValueError):
                supervised.readback(str(trial.origin), tag, trial.ids[other], trial.pin)
            supervised.readback(str(trial.origin), tag, trial.ids[tag], trial.pin)


if __name__ == "__main__" and sys.argv[1:] == ["--receive"]:
    sys.exit(receive())

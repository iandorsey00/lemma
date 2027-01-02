"""Run only from the offline wizard, in a full clone. No live host operations."""
from html import unescape
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import remote_service
from test_candidate_policy import stage_candidate_policy
from governance.supervised import Disposable
from governance import repair, supervised
from deployment.snapshot import snapshot, REMOTE
import test_release_management as fixtures
from scripts.fixtures import web_release_071 as legacy
from scripts import updater
import web_release as web

CANDIDATE = "123c4857cac8ae6dafd3e69d8da46d415e388543"
TARGET = "v0.11.0-rc.2"
TEST_BARRIER = "e0390f8e280fd490452f5feb674b1e732d43c019"
LEGACY = "342da1b7ff37b76c7bc63ba814ef500157e5083d"
BASE = "46e0ba9a9db69f05a6e69171bc03fe50a3e8402c"
BOOT = "713a2c494adcacc0f56c7f6cf6cfa86c4245bb61"
HISTORY = "42de9e268ebbe8aaf4465e664d5396dd5e583580"
MODELS = "4959837327f6c28a0bc1f4997c8458f532a96a09"
MEMORY = "e5f66ba52ab482f46b865f2b2edebd1ea9abd85f"
RC = "1b264a03cade16e3d8409d12959e80cc5c75458a"


provision_agent = remote_service.recovery_agent


class Journey(fixtures.Account):
    direct = False

    def live(self, version):
        # Account.setUp normally seeds a fabricated heartbeat. The journey
        # instead starts the installed worker once the first bridge is present.
        pass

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
        git("fetch", "-q", "--no-tags", ROOT, HISTORY + ":refs/heads/history")
        git("fetch", "-q", "--no-tags", ROOT, MODELS + ":refs/heads/models")
        git("fetch", "-q", "--no-tags", ROOT, MEMORY + ":refs/heads/memory")
        git("fetch", "-q", "--no-tags", ROOT, CANDIDATE + ":refs/heads/mobile")
        # The fixed 0.7.1 package list requires the helper in remote_service.
        git("fetch", "-q", "--no-tags", ROOT, BOOT + ":refs/heads/bridge")
        def validator_source(sha):
            service = git("show", sha+":remote_service.py")
            return service[service.index("def unique_fields"):service.index("def secondary")]
        self.assertEqual(validator_source(BOOT), validator_source(CANDIDATE))
        application = git("show", CANDIDATE+":memory.py")
        self.assertEqual(application, git("show", MEMORY+":memory.py"))
        validator = (ROOT/"deployment/memory_format.py").read_text()
        ranges = [('KINDS =', 'COMMANDS ='), ('MAX_ITEMS =', 'def category('), ('CATEGORIES =', 'SECRET ='), ('def require(ok):', 'def safe('), ('def validate(data,', 'def normalize(')]
        self.assertEqual(validator[validator.index("KINDS ="):].strip(),
                         "".join(application[application.index(a):application.index(b)] for a,b in ranges).strip())
        # Never import migration code from an archive or from a running worker.
        reader = git("show", MODELS+":history.py")
        excerpt = (ROOT/"deployment/history_schema.py").read_text()
        definitions = reader[reader.index("SCHEMA ="):reader.index("def fold(")]
        functions = reader[reader.index("def private("):reader.index("def snapshot(")]
        self.assertEqual(excerpt[excerpt.index("SCHEMA ="):].strip(), (definitions+functions).strip())
        self.assertIn(definitions, git("show", HISTORY+":history.py"))
        self.assertIn(definitions+reader[reader.index("def fold("):reader.index("def private(")]+functions,
                      git("show", CANDIDATE+":history.py"))
        if self.direct:
            # The direct household path never loads the historical policy patches.
            trial = Disposable(root)
        else:
            # Only a disposable authority copy may use the proposed build policy.
            stage_candidate_policy(root)
            shutil.copyfile(ROOT/"authority/signing.mjs", root/"authority/signing.mjs")
            (root/"deployment").mkdir()
            publisher = root/"deployment/publish-fixture.mjs"
            shutil.copyfile(ROOT/"deployment/publish-fixture.mjs", publisher)
        # Create the stable promotion in the isolated repository's temporary index.
        def promotion(candidate, version):
            git("read-tree", candidate)
            manifest = json.loads(git("show", candidate + ":release-manifest.txt"))
            manifest.update(version=version, en="Stable fixture", zh="稳定版测试")
            blob = git("hash-object", "-w", "--stdin", data=json.dumps(manifest).encode())
            git("update-index", "--cacheinfo", "100644", blob, "release-manifest.txt")
            commit = git("commit-tree", git("write-tree"), "-p", candidate, "-m", "Fixture promotion")
            git("update-ref", "refs/heads/stable-"+version, commit)
            return commit

        # Historical cancellation assertions raced their own background thread.
        # Backport only #11's test synchronization into isolated fixture commits
        # BEFORE proposal, CI simulation, authorization and signature.
        def synchronized_fixture(original):
            if self.direct or "--original-tests" in sys.argv:
                return original
            change = git("diff", "--no-color", MEMORY, TEST_BARRIER, "--", "test_history.py")
            self.assertIn("+        self.assertTrue(replacement.wait(2))", change)
            git("read-tree", original)
            git("apply", "--cached", "-", data=(change+"\n").encode())
            tree = git("write-tree")
            self.assertEqual(git("diff", "--name-only", original, tree), "test_history.py")
            if original == MEMORY:
                self.assertEqual(git("rev-parse", tree+":test_history.py"),
                                 git("rev-parse", TEST_BARRIER+":test_history.py"))
            result = git("commit-tree", tree, "-p", original, "-m", "Fixture test synchronization")
            git("update-ref", "refs/heads/test-"+original, result)
            print("Test-only fixture", original, "→", result, flush=True)
            return result

        if self.direct:
            releases = [("v0.7.4", BOOT)]
        else:
            history, models, memory = map(synchronized_fixture, (HISTORY, MODELS, MEMORY))
            stable = promotion(RC, "v0.8.0")
            stable_models = promotion(models, "v0.9.1")
            stable_history = promotion(history, "v0.9.0")
            subprocess.run(["/usr/bin/ssh-keygen", "-qt", "ed25519", "-N", "", "-f", "test"],
                           cwd=root, check=True, env=env)
            releases = [("v0.7.4", BOOT), ("v0.8.0-rc.1", RC), ("v0.8.0", stable),
                        ("v0.9.0-rc.1", history)]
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
            return real(args, **kwargs)

        self.enter(patch.object(subprocess, "run", commands))
        markers = [root/".config/local-intelligence/memory-personal.json", root/"conversation",
                   root/"Other/Remote/app/VERSION", self.data/"Documents/sample.md"]
        for f in markers:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("fictional " + f.name)
        trust = self.db.path.read_bytes()
        def history_call(code, scope, account=None, **request):
            # Use the fixture account root in place of macOS Application Support.
            script = """import sys, json
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from history import Store
print(json.dumps(Store(Path(sys.argv[2]), sys.argv[3]).request(json.load(sys.stdin))))"""
            result = real([sys.executable, "-IB", "-c", script, code, account or self.data, scope],
                          env=env, input=json.dumps(request).encode(), stdout=subprocess.PIPE, check=True)
            return json.loads(result.stdout)

        child = None

        def stop_worker():
            if child is not None and child.poll() is None:
                child.terminate()
                child.wait(timeout=10)

        self.addCleanup(stop_worker)

        def start_worker(version, since):
            nonlocal child
            stop_worker()
            self.assertEqual(web.installed(self.data), version)
            layout = "foreground" if version in ("v0.7.4", TARGET) else "legacy"
            child = subprocess.Popen([sys.executable, "-IB", ROOT/"deployment/serve_fixture.py",
                                      self.data, layout], env=env)
            deadline = time.monotonic()+12
            while time.monotonic() < deadline:
                self.assertIsNone(child.poll(), "Worker stopped before verifying Serve")
                if web.healthy(version, since) and web.read(self.data/"health").get("pid") == child.pid:
                    return
                time.sleep(0.1)
            self.fail("Missing private Serve heartbeat")

        def confirmed_install(sha, tag, recovery):
            confirmation = self.send("/updates")["confirmation"]
            self.assertEqual(confirmation["commit"], sha)
            self.send("/install", **confirmation)
            self.assertTrue(self.send("/software")["busy"])
            # Simulate launchd restart only. Keep the real health wait and checks.
            wait = recovery.wait_for_health
            def ready(version, since):
                self.assertEqual(web.installed(self.data), version)
                self.assertEqual(web.read(web.JOB)["phase"], "checking_health")
                start_worker(version, since)
                return wait(version, since)
            with patch.object(recovery, "wait_for_health", ready):
                recovery.supervise()
            self.assertEqual(self.send("/software")["phase"], "completed")
            self.assertEqual(self.send("/software")["running"], tag)
            return ready

        def check_candidate():
            self.assertEqual(web.installed(self.data), TARGET)
            self.assertEqual(self.db.path.read_bytes(), trust)
            self.assertEqual((self.app/"release.pub").read_bytes(), pin)
            # The actual bootstrap supervisor has a fixed asset list.
            for locale in ("", "zh-Hans"):
                html = unescape((self.app/"trusted_phone"/locale/"index.html").read_text())
                for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
                    self.assertIn(git("show", CANDIDATE+":"+name), html)
            home = root/"device-account"
            shutil.copytree(self.data, home/REMOTE)
            # Mac-only controls are deliberately absent from the web package.
            self.assertFalse((self.app/"remote_settings.py").exists())
            (home/"remote_settings.py").write_text(git("show", CANDIDATE+":remote_settings.py")+"\n")
            (home/"fixture").touch()
            real([sys.executable, "-IB", ROOT/"deployment/probe_devices.py", home],
                 env=dict(env, HOME=str(home)), check=True)

        ids = {}
        for tag, sha in releases:
            if not self.direct and sha == history:
                self.assertFalse((self.app/"history.py").exists())
                git("checkout", "--quiet", "--detach", HISTORY, cwd=checkout)
                for scope, token in (("personal", "a"*32), ("work", "b"*32)):
                    ids[scope] = history_call(checkout, scope, op="create", token=token)["id"]
                    history_call(checkout, scope, op="rename", id=ids[scope], rev=1, title="Sample "+scope)
                self.assertNotEqual(ids["personal"], ids["work"])
                print("New desktop store with pre-history worker verified", flush=True)
            if self.direct:
                trial.publish(tag, trial.ids[tag])
            else:
                real(["node", publisher if sha == history else ROOT/"deployment/publish-fixture.mjs", BASE, sha, tag],
                     cwd=root, env=env, check=True)
            self.assertFalse(web.JOB.exists())
            if sha == BOOT:
                if self.direct:
                    # Reproduce the 0.7.1 package layout on the published bridge.
                    git("checkout", "--quiet", "--detach", "08a682e4c47ed8fd055b5981cba7bf962bd803c6",
                        cwd=checkout)
                    self.app.rename(root/"original-071")
                    legacy.package(checkout, self.app, root/"test.pub", root/"test.pub")
                    child = subprocess.Popen([sys.executable, "-IB", ROOT/"deployment/serve_fixture.py",
                                              self.data, "foreground"], env=env)
                    for _ in range(120):
                        self.assertIsNone(child.poll())
                        if (self.data/"ready").exists():
                            break
                        time.sleep(.1)
                    self.assertTrue((self.data/"ready").exists())
                    self.assertFalse((self.data/"health").exists())
                    stop_worker()
                    with patch.object(supervised, "REMOTE", str(repo)):
                        with self.assertRaises(ValueError):
                            repair.stage(trial.ids[TARGET])
                        digests = repair.stage(trial.ids[tag])
                    with self.assertRaises(ValueError):
                        repair.exchange("activate", ("0"*64, digests[1]))
                    web.JOB.touch()
                    with self.assertRaises(ValueError):
                        repair.exchange("activate", digests)
                    web.JOB.unlink()
                    repair.exchange("activate", digests)
                    repair.exchange("restore", digests)
                    self.assertEqual(web.installed(self.data), "v0.7.3")
                    self.assertEqual(web.digest(self.app), digests[0])
                    repair.exchange("activate", digests)
                    print("Reproduced ready without health, signed local repair and rollback passed")
                else:
                    offer = legacy.Offer()
                    info = offer.check("demo")
                    self.assertEqual(info["latest"], tag)
                    offer.install("demo", dict(confirm=tag, token=info["token"]), lambda: True)
                self.assertEqual(self.db.path.read_bytes(), trust)
                start_worker(tag, time.time())
                if self.direct:
                    # Hold longer than the production freshness window, even on fast CI.
                    before = web.read(self.data/"health")
                    time.sleep(42)
                    after = web.read(self.data/"health")
                    self.assertEqual((after["started"], after["pid"]), (before["started"], child.pid))
                    self.assertGreater(after["time"], before["time"])
                    self.assertTrue(web.healthy(tag, before["started"]))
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
                ready = confirmed_install(sha, tag, recovery)
            self.assertEqual(web.installed(self.data), tag)
            self.assertEqual(self.db.path.read_bytes(), trust)
            self.assertEqual((self.app/"release.pub").read_bytes(), pin)
            self.assertFalse(self.send("/resume").get("access"))
            for f in markers:
                self.assertEqual(f.read_text(), "fictional " + f.name)
            print("Installed and checked", tag, flush=True)

        self.assertEqual(self.send("/software")["desktop"], "0.7.2")
        if self.direct:
            trial.publish(TARGET, trial.ids[TARGET])
            ready = confirmed_install(CANDIDATE, TARGET, recovery)
            check_candidate()
            if sys.platform == "darwin":
                # Stage the desktop from the verified RC, never the operations tree.
                git("checkout", "--quiet", "--detach", CANDIDATE, cwd=checkout)
                out = root/"native"
                home = root/"native-home"
                home.mkdir()
                stage = dict(env, HOME=str(home), LOCAL_INTELLIGENCE_BUILD_DIR=str(out),
                             LEMMA_RELEASE_KEY=str(root/"test.pub"))
                real(["/bin/zsh", "scripts/build-mac.zsh"], cwd=checkout, env=stage, check=True)
                bundle = out/"Lemma.app/Contents"
                import plistlib
                info = plistlib.loads((bundle/"Info.plist").read_bytes())
                self.assertEqual(info["CFBundleShortVersionString"], "0.11.0")
                self.assertEqual(info["CFBundleVersion"], "16")
                resources = bundle/"Resources"
                self.assertEqual((resources/"release.pub").read_bytes(), (root/"test.pub").read_bytes())
                for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
                    self.assertEqual((resources/name).read_bytes(), (checkout/name).read_bytes())
                interpreter = (resources/"python-path").read_text().strip()
                real([interpreter, "-IB", ROOT/"governance/runtime_check.py"], env=stage, check=True)
            # Exercise the installed candidate's Offer instead of the kit's
            # historical controller. The old supervisor lacks the final guard.
            path = self.data/"Recovery/web_release.py"
            def load_release(file):
                spec = importlib.util.spec_from_file_location("rehearsal_release", file)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                module.DATA, module.JOB, module.STATE = self.data, web.JOB, web.STATE
                return module
            client = load_release(self.app/"web_release.py")
            offer = client.Offer()
            generation = self.db.check("key")
            with self.assertRaises(PermissionError):
                offer.request(self.db, generation, "/restore", {})
            # Use the candidate's real local refresh in this disposable tree.
            script = """import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import remote_service, web_release
remote_service.DATA = Path(sys.argv[1]).parent
web_release.JOB = remote_service.DATA/"jobs/current"
remote_service.refresh_recovery()"""
            real([sys.executable, "-IB", "-c", script, self.app], env=env, check=True)
            recovery = load_release(path)
            for expected in ("v0.7.4", TARGET):
                if expected == TARGET:
                    # Return using the legacy bridge request contract.
                    confirm = self.send("/restore")["confirmation"]
                    self.send("/install", **confirm)
                else:
                    confirm = offer.request(self.db, generation, "/restore", {})["confirmation"]
                    offer.request(self.db, generation, "/install", confirm)
                self.assertEqual(confirm["confirm"], expected)
                with patch.object(recovery, "wait_for_health", ready):
                    recovery.supervise()
                self.assertEqual(web.installed(self.data), expected)
                self.assertEqual(self.db.path.read_bytes(), trust)
            print("Direct bootstrap to candidate, explicit downgrade and return passed", flush=True)
            return
        for scope, cid in ids.items():
            row = history_call(self.app, scope, op="read", id=cid)
            self.assertEqual(row["title"], "Sample "+scope)
        databases = {f: f.read_bytes() for f in (self.data/"Conversations").glob("*.sqlite")}
        self.assertEqual(len(databases), 2)
        for expected in ("v0.8.0", "v0.9.0-rc.1"):
            confirm = self.send("/restore")["confirmation"]
            self.assertEqual(confirm["confirm"], expected)
            self.send("/install", **confirm)
            with patch.object(recovery, "wait_for_health", ready):
                recovery.supervise()
            self.assertEqual(self.send("/software")["phase"], "restored")
            self.assertEqual(web.installed(self.data), expected)
            self.assertEqual((self.app/"history.py").exists(), expected == "v0.9.0-rc.1")
            self.assertEqual(self.db.path.read_bytes(), trust)
            for file, data in databases.items():
                self.assertEqual(file.read_bytes(), data)
            for scope, cid in ids.items():
                self.assertEqual(history_call(checkout, scope, op="read", id=cid)["title"], "Sample "+scope)
            print("Verified code restore and preserved databases", expected, flush=True)

        # Exercise the actual 0.9 database schema through account backup and staging.
        account = root/"fictional-account"
        location = account/REMOTE
        location.parent.mkdir(parents=True)
        shutil.copytree(self.data, location)
        snapshot("backup", "account", account, root/"backup")
        snapshot("restore", "account", root/"backup", root/"restore")
        for scope, cid in ids.items():
            row = history_call(checkout, scope, root/"restore"/REMOTE, op="read", id=cid)
            self.assertEqual(row["title"], "Sample "+scope)
        print("Verified both staged histories in the candidate reader", flush=True)

        # Run the actual pre-history controller against the restored account.
        git("checkout", "--quiet", "--detach", BASE, cwd=checkout)
        staged = root/"restore"/REMOTE
        for scope, cid in ids.items():
            database = staged/"Conversations"/(scope+".sqlite")
            before = database.read_bytes()
            result = real([sys.executable, "-IB", checkout/"desktop.py"],
                          env=dict(env, HOME=str(root/"restore")), check=True, stdout=subprocess.PIPE,
                          input=json.dumps(dict(action="identity", scope=scope)).encode())
            self.assertIn("assistant", json.loads(result.stdout))
            self.assertEqual(before, database.read_bytes())
            self.assertEqual(history_call(staged/"app", scope, staged, op="read", id=cid)["id"], cid)
        print("0.7.2 desktop controller and staged 0.9 reader verified", flush=True)

        for tag, sha in (("v0.9.0", stable_history), ("v0.9.1-rc.1", models)):
            real(["node", publisher, BASE, sha, tag], cwd=root, env=env, check=True)
            ready = confirmed_install(sha, tag, recovery)
            self.assertEqual(self.db.path.read_bytes(), trust)
            self.assertEqual((self.app/"release.pub").read_bytes(), pin)
            print("Installed and checked", tag, flush=True)
        git("checkout", "--quiet", "--detach", HISTORY, cwd=checkout)
        for scope, cid in ids.items():
            row = history_call(self.app, scope, op="read", id=cid)
            self.assertEqual(row["preference"], "quality")
            history_call(self.app, scope, op="select", id=cid, rev=row["rev"], preference="fast")
            self.assertEqual(history_call(checkout, scope, op="read", id=cid)["title"], "Sample "+scope)
        account = root/"models-account"
        shutil.copytree(self.data, account/REMOTE)
        snapshot("backup", "account", account, root/"models-backup")
        snapshot("restore", "account", root/"models-backup", root/"models-restore")
        staged = root/"models-restore"/REMOTE
        for scope, cid in ids.items():
            self.assertEqual(history_call(staged/"app", scope, staged, op="read", id=cid)["preference"], "fast")
            self.assertEqual(history_call(checkout, scope, staged, op="read", id=cid)["title"], "Sample "+scope)
        print("Both 7C and 7E readers accepted both restored scopes", flush=True)

        for tag, sha in (("v0.9.1", stable_models), ("v0.10.0-rc.1", memory),
                         ("v0.10.0", promotion(memory, "v0.10.0")), (TARGET, CANDIDATE)):
            real(["node", publisher, BASE, sha, tag], cwd=root, env=env, check=True)
            confirmed_install(sha, tag, recovery)
            self.assertEqual(self.db.path.read_bytes(), trust)
            self.assertEqual((self.app/"release.pub").read_bytes(), pin)
            print("Installed and checked", tag, flush=True)

        check_candidate()
        source = root/"memory-account"
        shutil.copytree(self.data, source/REMOTE)
        def review(home, scope, op, **fields):
            args = dict(scope=scope, memory=True, op=op, **fields)
            if op != "list":
                args["confirm"] = op
            result = real([sys.executable, "-IB", home/REMOTE/"app"/"history.py"],
                          input=json.dumps(args).encode(), env=dict(env,HOME=str(home)),
                          check=True,stdout=subprocess.PIPE)
            return json.loads(result.stdout)
        for scope in ids:
            self.assertTrue(review(source,scope,"enable",rev=0)["ok"])
            self.assertTrue(review(source,scope,"add",rev=1,text="Demo "+scope,category="knowledge")["ok"])
        snapshot("backup","account",source,root/"memory-copy")
        restored = root/"restored-memory"
        snapshot("restore","account",root/"memory-copy",restored)
        git("checkout","--quiet","--detach",MODELS,cwd=checkout)
        for scope in ids:
            state = review(restored,scope,"list")
            self.assertEqual([r["text"] for r in state["rows"]],["Demo "+scope])
            self.assertTrue(review(restored,scope,"legacy",rev=2)["ok"])
            previous = real([sys.executable, "-IB", checkout/"desktop.py"],
                            env=dict(env, HOME=str(restored)), check=True, stdout=subprocess.PIPE,
                            input=json.dumps(dict(action="memories",scope=scope)).encode())
            self.assertEqual(json.loads(previous.stdout)["memories"][0]["text"],"Demo "+scope)
        print("Restored both memory scopes and verified explicit downgrade with 7E",flush=True)


if __name__ == "__main__":
    direct = Journey()
    direct.direct = True
    result = unittest.TextTestRunner().run(unittest.TestSuite([direct] if "--direct" in sys.argv else [direct, Journey()]))
    sys.exit(not result.wasSuccessful())

"""Personal chat for one revocable browser. No reusable bearer tokens."""
import base64
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager

from chat_contract import CAPABILITIES, ChatEndpoint, context_answer
from web_release import Offer, grant as update_grant
from remote_chat import Rejected, Handler, unique

ROOT = Path(__file__).resolve().parent
HISTORY_RIGHTS = ("read", "write", "organize", "delete", "export")
MAX_AGE = 180 * 86400


class Registry:
    def __init__(self, root):
        self.root = root
        self.path = root / "trust.json"
        self.temporary = None

    @contextmanager
    def locked(self, write=False):
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            info = os.fstat(fd)
            if info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise PermissionError("Expected a private remote directory")
            fcntl.flock(fd, fcntl.LOCK_EX)
            if os.path.lexists(self.path):
                info = self.path.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                        info.st_uid != os.getuid() or info.st_mode & 0o077):
                    raise PermissionError("Unsafe registry")
                state = json.loads(self.path.read_text())
            else:
                state = {}
            yield state
            if write:
                with tempfile.NamedTemporaryFile("w", dir=self.root, delete=False) as out:
                    json.dump(state, out)
                    out.flush()
                    os.fsync(out.fileno())
                os.replace(out.name, self.path)
        finally:
            os.close(fd)

    def invite(self):
        code = f"{secrets.randbelow(10**10):010d}"
        with self.locked(True) as state:
            state["invite"] = dict(digest=hashlib.sha256(code.encode()).hexdigest(),
                                   until=time.time()+300, left=5)
        return code

    def enroll(self, code, key, *, replace=True):
        with self.locked(True) as state:
            ticket = state.get("invite")
            if not ticket or time.time() >= ticket["until"]:
                raise Rejected()
            valid = hmac.compare_digest(hashlib.sha256(code.encode()).hexdigest(), ticket["digest"])
            if valid and not replace and state.get("browser", {}).get("until", 0) > time.time():
                # Only disclose an existing pairing after verifying a live Mac code.
                raise Rejected(409)
            ticket["left"] -= 1
            if valid or ticket["left"] <= 0:
                del state["invite"]
            if valid:
                state["browser"] = dict(key=key, until=time.time()+MAX_AGE,
                                        generation=secrets.token_hex(16))
        if not valid:
            raise Rejected()

    def revoke(self, generation=None):
        with self.locked(True) as state:
            if generation and state.get("browser", {}).get("generation") != generation:
                raise Rejected(401)
            prior = state.pop("browser", None)
            state.pop("invite", None)
        # Release the registry lock before taking the job lock. Other processes
        # are detected independently by the job watcher.
        if prior and self.temporary:
            self.temporary.revoke(prior["generation"])

    def set_access(self, generation, modes, *, expected_revision=None):
        """Local control only. Enrollment replaces the entire browser record."""
        if not set(modes) <= set(CAPABILITIES):
            raise ValueError("Unknown access mode")
        with self.locked(True) as state:
            device = state.get("browser")
            if (not device or device["generation"] != generation
                    or time.time() >= device["until"]):
                raise ValueError("Pairing changed or expired")
            if expected_revision is not None and device.get("revision", "") != expected_revision:
                raise ValueError("Permissions changed")
            device["access"] = sorted(set(modes))
            device["revision"] = secrets.token_hex(16)

    def access(self, generation):
        with self.locked() as state:
            device = state.get("browser")
            if (not device or device["generation"] != generation
                    or time.time() >= device["until"]):
                raise Rejected(401)
            modes = device.get("access", [])
            if type(modes) is not list or not set(modes) <= set(CAPABILITIES):
                raise Rejected()
            return modes, device.get("revision")

    def history_grant(self, generation):
        with self.locked() as state:
            return grant(state, generation)

    def check(self, key):
        with self.locked() as state:
            device = state.get("browser")
            if not device or time.time() >= device["until"] or key != device["key"]:
                raise Rejected(401)
            return device["generation"]


def grant(state, generation):
    device = state.get("browser", {})
    if device.get("generation") != generation or time.time() >= device.get("until", 0):
        raise Rejected(401)
    rights = device.get("history", [])
    sources = device.get("access", [])
    if (type(rights) is not list or type(sources) is not list
            or not set(rights) <= set(HISTORY_RIGHTS) or not set(sources) <= set(CAPABILITIES)):
        raise Rejected()
    return rights, sources, device.get("revision")


def verify(key, signature, message):
    if len(key) != 88 or len(signature) != 88:
        raise Rejected(401)
    body = b"\n".join([key.encode("ascii"), signature.encode("ascii"),
                       base64.b64encode(message)])
    result = subprocess.run([ROOT / "verify-browser"], input=body, timeout=5,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode:
        raise Rejected(401)


class Trusted:
    def __init__(self, login, origin, name, endpoint, registry):
        self.login, self.origin, self.name = login, origin, name
        self.endpoint, self.registry = endpoint, registry
        self.logo = None
        self.offer = Offer()
        self.live = None
        self.nonces = {}
        self.lock = threading.Lock()
        self.busy = threading.Lock()
        self.ended = threading.Event()

    def welcome(self):
        result = {"name":self.name}
        if not (ROOT / "history.py").is_file():
            result["legacyPackage"] = True
        if self.logo:
            result["logo"] = base64.b64encode(self.logo).decode("ascii")
        # Only an authenticated browser gets this fixed, private UI asset.
        image = self.registry.root / "wallpaper.jpg"
        if image.exists():
            info = image.lstat()
            if (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                    and info.st_nlink == 1 and not info.st_mode & 0o077 and info.st_size < 4000000):
                data = image.read_bytes()
                if data.startswith(bytes.fromhex("ffd8ff")):
                    result["wallpaper"] = base64.b64encode(data).decode("ascii")
        return result

    def challenge(self):
        with self.lock:
            now = time.monotonic()
            self.nonces = {k:v for k,v in self.nonces.items() if v>now}
            if len(self.nonces) >= 64:
                raise Rejected(429)
            nonce = secrets.token_urlsafe(32)
            self.nonces[nonce] = now + 60
            return {"nonce":nonce}

    def memory_review(self, generation, data):
        from history import review_memory
        from memory import CapacityError
        if type(data) is not dict:
            raise Rejected()
        known = None
        if set(data) == {"op", "known"} and data["op"] == "list":
            known = data["known"]
            if not isinstance(known, str) or len(known)>64 or not known.isascii():
                raise Rejected()
            data = {"op":"list"}
        with self.registry.locked() as state:
            history, sources, revision = expected = grant(state, generation)
            permissions = state["browser"].get("memory", [])
            if "read" not in permissions or "memories" not in sources:
                raise Rejected()
            if data.get("op") != "list" and data.get("grant") != revision:
                raise Rejected(409)

        @contextmanager
        def guard():
            with self.registry.locked() as state:
                if (self.ended.is_set() or grant(state, generation) != expected or
                        state["browser"].get("memory", []) != permissions):
                    raise Rejected()
                yield
        try:
            result = review_memory(self.registry.root, "personal", data, sources,
                                   "write" in permissions, guard, "read" in history)
            response = dict(result, grant=revision)
            if known is not None:
                # Include changing suggestions, date-based expiry and permissions,
                # even when the underlying file revision is unchanged.
                stamp = hashlib.sha256(json.dumps(response,sort_keys=True).encode()).hexdigest()
                if hmac.compare_digest(stamp, known):
                    response = {"unchanged":True}
                response["stamp"] = stamp
            with guard():
                return response
        except CapacityError as exc:
            raise Rejected(413 if exc.reason == "bytes" else 422) from None
        except (ValueError, TypeError, KeyError, RuntimeError, OSError):
            raise Rejected(409) from None

    def continuity(self, generation, path, data):
        # Lazy loading preserves startup under the historical packager.
        from history import Store, Temporary
        rights, sources, revision = expected = self.registry.history_grant(generation)

        @contextmanager
        def guard():
            with self.registry.locked() as state:
                try:
                    if self.ended.is_set() or grant(state, generation) != expected:
                        raise PermissionError
                except Rejected:
                    raise PermissionError from None
                yield

        try:
            if path == "/live":
                with self.lock:
                    if self.live is None:
                        self.live = Temporary(self.registry.root)
                        self.registry.temporary = self.live
                    reply = self.live.request(generation, revision, sources, guard, data)
            else:
                store = Store(self.registry.root, "personal", rights, sources, guard)
                reply = store.request(data, background=True)
            with guard():
                return reply
        except PermissionError:
            raise Rejected()
        except BlockingIOError:
            raise Rejected(429)
        except RuntimeError:
            raise Rejected(409)

    def signed(self, path, raw, key, signature, nonce):
        with self.lock:
            if self.nonces.pop(nonce, 0) <= time.monotonic() or self.ended.is_set():
                raise Rejected(401)
        if path not in ("/memory","/history","/live","/pair","/resume","/context","/chat","/end","/software","/cancel","/channel","/updates","/restore","/install"):
            raise Rejected(404)
        if path != "/pair":
            generation = self.registry.check(key)
        verify(key, signature, f"Lemma/1\n{self.origin}\n{path}\n{nonce}\n".encode()+raw)
        data = json.loads(raw.decode(), object_pairs_hook=unique)
        if path == "/pair":
            if type(data) is not dict or set(data) not in ({"code"}, {"code", "replace"}) or not isinstance(data["code"],str):
                raise Rejected()
            if type(data.get("replace", False)) is not bool:
                raise Rejected()
            self.registry.enroll(data["code"], key, replace=data.get("replace",False))
            return self.welcome()
        if path == "/end":
            self.registry.revoke(generation)
            return {"ended":True}
        if self.registry.check(key) != generation:
            raise Rejected(401)
        if path == "/memory":
            return self.memory_review(generation, data)
        if path in ("/live", "/history"):
            return self.continuity(generation, path, data)
        if path == "/resume":
            result = {} if data == {"permissions": True} else self.welcome()
            with self.registry.locked() as state:
                rights, modes, revision = grant(state, generation)
                if modes:
                    result["access"] = modes
                if revision:
                    result["revision"] = revision
                try:
                    update_grant(state, generation)
                    result["updates"] = True
                except PermissionError:
                    pass
                if "memories" in modes and "read" in state["browser"].get("memory", []):
                    result["memory"] = True
            if rights and not result.get("legacyPackage"):
                result["history"] = rights
            return result
        if not self.busy.acquire(False):
            raise Rejected(429)
        try:
            if path == "/context":
                if type(data) is not dict or set(data) != {"mode", "text"}:
                    raise Rejected()
                mode = data["mode"]
                context_grant = self.registry.access(generation)
                if mode not in context_grant[0]:
                    raise Rejected()
                question = ChatEndpoint.question({"action": "chat", "text": data["text"]})
                reply = context_answer(self.registry.root, mode, question)
                if self.registry.access(generation) != context_grant:
                    raise Rejected()
            elif path in ("/software", "/cancel", "/channel", "/updates", "/restore", "/install"):
                try:
                    reply = self.offer.request(self.registry, generation, path, data)
                except PermissionError:
                    raise Rejected()
            else:
                reply = self.endpoint.handle(data)
            if self.ended.is_set() or self.registry.check(key) != generation:
                raise Rejected(401)
            return reply
        finally:
            self.busy.release()


class TrustedHandler(Handler):
    def route(self):
        if self.command == "GET":
            return super().route()
        s = self.server.session
        if (self.one("Tailscale-User-Login") != s.login or self.one("Origin") != s.origin
                or self.one("Content-Type") != "application/json"):
            raise Rejected()
        length = self.one("Content-Length")
        if ("Transfer-Encoding" in self.headers or not length.isascii() or not length.isdecimal()
                or len(length)>4 or int(length)>4096):
            raise Rejected(413)
        raw = self.rfile.read(int(length))
        if len(raw) != int(length):
            raise Rejected(400)
        if self.path == "/challenge":
            return self.reply(200, s.challenge())
        self.reply(200, s.signed(self.path, raw, self.one("X-Lemma-Key"),
                                self.one("X-Lemma-Signature"), self.one("X-Lemma-Nonce")))

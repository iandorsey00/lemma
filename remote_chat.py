"""One foreground, account-bound Personal chat on a private Tailscale Serve URL."""
import hashlib
import hmac
import http.server
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from chat_contract import local_chat
from conversation import assistant


class Rejected(Exception):
    def __init__(self, status=403):
        self.status = status


class Session:
    def __init__(self, login, origin, name, endpoint):
        self.login, self.origin = login, origin
        self.name, self.endpoint = name, endpoint
        self.code = f"{secrets.randbelow(10**10):010d}"
        self.expires = time.monotonic() + 300
        self.attempts = 5
        self.digest = None
        self.lock = threading.Lock()
        self.busy = threading.Lock()
        self.ended = threading.Event()

    def stop(self):
        with self.lock:
            self.digest = self.code = None
            self.ended.set()

    def authorize(self, token):
        if (self.ended.is_set() or not self.digest or time.monotonic() >= self.expires
                or not hmac.compare_digest(self.digest, hashlib.sha256(token.encode()).digest())):
            raise Rejected(401)

    def post(self, path, data, token):
        with self.lock:
            if self.ended.is_set() or time.monotonic() >= self.expires:
                raise Rejected(401)
            if path == "/pair":
                if not self.code or self.attempts <= 0:
                    raise Rejected()
                self.attempts -= 1
                if (type(data) is not dict or set(data) != {"code"}
                        or not isinstance(data["code"], str)
                        or not hmac.compare_digest(data["code"].encode(), self.code.encode())):
                    if not self.attempts:
                        self.ended.set()
                    raise Rejected()
                secret = secrets.token_urlsafe(32)
                self.digest = hashlib.sha256(secret.encode()).digest()
                self.code = None
                self.expires = time.monotonic() + 12 * 3600
                return {"token": secret, "name": self.name}
            self.authorize(token)
            if path == "/end":
                self.digest = None
                self.ended.set()
                return {"ended": True}
            if path != "/chat":
                raise Rejected(404)
        if not self.busy.acquire(False):
            raise Rejected(429)
        try:
            with self.lock:
                self.authorize(token)
            answer = self.endpoint.handle(data)
            with self.lock:
                self.authorize(token)
            return answer
        finally:
            self.busy.release()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError()
    return result


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "Lemma"
    sys_version = ""

    def log_message(self, *args):
        pass

    def reply(self, status, data, kind="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind if kind == "image/png" else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = ("default-src 'none'; connect-src 'self'; manifest-src 'self'; "
                  "script-src 'self'; worker-src 'self'; style-src 'self'; img-src 'self' data:; "
                  "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if self.path == "/pairing.js":
            policy = "default-src 'none'; connect-src 'none'"
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def one(self, field):
        values = self.headers.get_all(field, [])
        if len(values) != 1:
            raise Rejected()
        return values[0]

    def route(self):
        session = self.server.session
        if self.one("Tailscale-User-Login") != session.login:
            raise Rejected()
        if self.command == "GET":
            if self.path not in self.server.assets:
                raise Rejected(404)
            self.reply(200, *self.server.assets[self.path])
            return
        if self.one("Origin") != session.origin or self.one("Content-Type") != "application/json":
            raise Rejected()
        length = self.one("Content-Length")
        if "Transfer-Encoding" in self.headers or not re.fullmatch("[0-9]{1,4}", length) or int(length)>4096:
            raise Rejected(413)
        token = ""
        if self.path != "/pair":
            auth = self.one("Authorization")
            if not auth.startswith("Bearer "):
                raise Rejected(401)
            token = auth[7:]
        data = json.loads(self.rfile.read(int(length)).decode(), object_pairs_hook=unique)
        self.reply(200, session.post(self.path, data, token))

    def do_GET(self):
        try:
            self.route()
        except Rejected as exc:
            self.reply(exc.status, {})
        except (ValueError, RecursionError):
            self.reply(400, {})
        except Exception:
            self.reply(503, {})

    do_POST = do_GET


class Server(http.server.ThreadingHTTPServer):
    def __init__(self, session, handler=Handler, folder="phone"):
        self.session = session
        self.slots = threading.BoundedSemaphore(12)
        self.assets = {url: ((ROOT / folder / file).read_bytes(), mime)
                       for url, file, mime in [("/", "index.html", "text/html"),
                                               ("/app.js", "app.js", "text/javascript"),
                                               ("/style.css", "style.css", "text/css")]}
        super().__init__(("127.0.0.1", 0), handler)

    def process_request(self, request, address):
        request.settimeout(8)
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()

    def handle_error(self, *args):
        pass


def server_identity(info):
    me = info["Self"]
    host = me["DNSName"].rstrip(".").lower()
    login = info["User"][str(me["UserID"])]["LoginName"]
    if (info.get("BackendState") != "Running" or not login or not login.isascii()
            or not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+\.ts\.net", host)):
        raise ValueError()
    return login, "https://" + host + ":8443"


def main():
    if sys.argv[1:] != ["start"]:
        sys.exit("Use python3 -IB remote_chat.py start")
    ts = shutil.which("tailscale") or "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    if not os.path.isfile(ts):
        sys.exit("Install Tailscale and sign in on the Mac and iPhone first.")
    def query(*args):
        return json.loads(subprocess.check_output([ts, *args, "--json"], timeout=12))
    try:
        login, origin = server_identity(query("status"))
        config = query("serve", "status") or {}
        if config.get("AllowFunnel") or "8443" in (config.get("TCP") or {}):
            sys.exit("Existing Funnel or port 8443 configuration. No changes made.")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        sys.exit("Check Tailscale sign-in and CLI access. No listener opened.")
    session = Session(login, origin, assistant("personal").name, local_chat("personal"))
    with Server(session) as server:
        server.timeout = 0.5
        child = subprocess.Popen([ts, "serve", "--https=8443",
                                  f"http://127.0.0.1:{server.server_port}"])
        try:
            signal.signal(signal.SIGTERM, lambda *_: session.ended.set())
            signal.signal(signal.SIGHUP, lambda *_: session.ended.set())
            print("Open in Safari on your phone:", origin, flush=True)
            print("One-time pairing code (5 minutes):", session.code, flush=True)
            print("Keep this window open. Ctrl-C revokes access. Do not share this output.", flush=True)
            paired = False
            while not session.ended.is_set() and time.monotonic() < session.expires:
                if child.poll() is not None:
                    sys.exit("Tailscale Serve stopped. Check HTTPS setup and port availability.")
                server.handle_request()
                if not paired and session.digest:
                    paired = True
                    print("One browser paired. Access expires in 12 hours.", flush=True)
        except KeyboardInterrupt:
            pass
        finally:
            session.stop()
            if child.poll() is None:
                child.send_signal(signal.SIGINT)
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.terminate()
            print("Remote chat closed.")


if __name__ == "__main__":
    main()

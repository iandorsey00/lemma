"""Explicit, offline routing gate for Playwright. Only the paired page's
static resources are unsigned GETs. A signed fixture must still verify POSTs.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from remote_service import home_assets

PUBLIC = home_assets()
HEADERS = ("x-lemma-key", "x-lemma-signature", "x-lemma-nonce")


def dispatch(route, origin, locale="", *, assets=PUBLIC, read=None):
    """Serve or reject here, returning only permitted POST paths to callers."""
    request = route.request
    if not request.url.startswith(origin + "/"):
        route.abort()
        return None
    path = request.url[len(origin):]
    if request.method == "GET":
        if path in PUBLIC:
            body, mime = assets[path]
        elif path in ("/", "/app.js", "/style.css"):
            file = Path("trusted_phone") / (path[1:] or Path(locale) / "index.html")
            body = read(file) if read else (ROOT / file).read_bytes()
            mime = {"/": "text/html", "/app.js": "text/javascript", "/style.css": "text/css"}[path]
        else:
            route.fulfill(status=404, body="")
            return None
        headers = {"Cache-Control": "no-store"}
        if path == "/pairing.js":
            headers["Content-Security-Policy"] = "default-src 'none'; connect-src 'none'"
        route.fulfill(body=body, content_type=mime, headers=headers)
        return None
    if request.method != "POST" or path in PUBLIC or path in ("/", "/app.js", "/style.css"):
        route.fulfill(status=404, body="")
        return None
    if path != "/challenge" and not all(request.headers.get(h) for h in HEADERS):
        route.fulfill(status=401, json={})
        return None
    return path

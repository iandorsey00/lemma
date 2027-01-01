"""Pure format checks pinned against the reviewed application in rehearse.py.
Never load code from an account, archive or installation.
"""
import datetime
import json
import re

KINDS = {"project", "interest", "preference", "relationship", "fact"}
MAX_ITEMS = 50
MAX_BYTES = 4096
ADVANCED_ITEMS = 500
ADVANCED_BYTES = 65536
FILE_LIMIT = 2 * 1024 * 1024


class CapacityError(ValueError):
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def usage(items):
    return dict(count=len(items), used=sum(len(v["text"].encode()) for v in items.values()),
                limit=ADVANCED_ITEMS, budget=ADVANCED_BYTES)


def valid_text(text):
    return (
        isinstance(text, str)
        and text.isprintable()
        and text.strip()
        and len(text.encode()) <= 512
    )


def validate_legacy(data, *, advanced=False):
    if not isinstance(data, dict) or set(data) != {"revision", "items"}:
        raise ValueError("Unexpected memory format.")
    rev, items = data["revision"], data["items"]
    if type(rev) is not int or rev < 0 or not isinstance(items, dict):
        raise ValueError("Invalid memory version.")
    for key, item in items.items():
        if (
            not key.isascii()
            or not key.isdecimal()
            or not 0 < int(key) <= rev
            or not isinstance(item, dict)
            or not {"text", "docs"} <= set(item) <= {"text", "docs", "kind", "source", "topics"}
            or item.get("source", "user") not in ("user", "confirmed", "inferred")
            or ("topics" in item and (
                not isinstance(item["topics"], list) or not 1 <= len(item["topics"]) <= 24
                or not all(valid_text(t) and len(t) <= 48 for t in item["topics"])
            ))
            or (
                "kind" in item
                and (not isinstance(item["kind"], str) or item["kind"] not in KINDS)
            )
            or not valid_text(item["text"])
            or type(item["docs"]) is not bool
        ):
            raise ValueError("Invalid saved memory.")
    stats = usage(items)
    if not advanced:
        if (stats["count"] > MAX_ITEMS or stats["used"] > MAX_BYTES
                or len(json.dumps(data, ensure_ascii=False, indent=2).encode()) > 32768):
            raise CapacityError("legacy", "Legacy limit exceeded. Resolve entries over 50 records or 4096 text bytes first.")
    elif stats["count"] > ADVANCED_ITEMS:
        raise CapacityError("count", "All 500 slots are full. Edit, replace or forget a record.")
    elif stats["used"] > ADVANCED_BYTES:
        raise CapacityError("bytes", "Memory text exceeds 65536 UTF-8 bytes. Shorten it or forget a record.")


CATEGORIES = ("identity", "preference", "knowledge", "episodic", "inference")
POLICIES = ("off", "explicit", "selective", "occasional")
def require(ok):
    if not ok:
        raise ValueError("Invalid memory or stale review.")


def validate(data, scope="personal"):
    if "schema" not in data:
        return validate_legacy(data)
    require(set(data) == {"schema", "scope", "revision", "items", "meta", "policy",
                          "since", "dismissed", "muted"})
    require(type(data["schema"]) is int and data["schema"] == 2 and data["scope"] == scope)
    validate_legacy(dict(items=data["items"], revision=data["revision"]), advanced=True)
    require(data["policy"] in POLICIES and type(data["since"]) is int)
    require(type(data["dismissed"]) is list and len(data["dismissed"]) <= 256 and
            all(re.fullmatch("[a-f0-9]{64}", x) for x in data["dismissed"]))
    require(type(data["muted"]) is list and len(data["muted"]) <= 5 and set(data["muted"]) <= set(CATEGORIES))
    require(type(data["meta"]) is dict and data["meta"].keys() == data["items"].keys())
    for key, m in data["meta"].items():
        require(type(m) is dict and set(m) == {"category","origin","chat","turn","state","pinned",
                                              "updated","created","expires","review","replaces"})
        require(m["category"] in CATEGORIES and m["state"] in ("active", "archived", "outdated"))
        require(m["origin"] in ("legacy", "manual", "saved", "edited", "reviewed"))
        require(type(m["pinned"]) is bool and all(type(m[k]) is int and 0 <= m[k] < 2**40
                                                  for k in ("created", "updated")))
        for field in ("review", "expires"):
            value = m[field]
            require(value == "" or datetime.date.fromisoformat(value).isoformat() == value)
        require(m["replaces"] == "" or (m["replaces"].isdecimal() and int(m["replaces"]) < int(key)))
        require((m["chat"] == "" and m["turn"] == "") or
                (re.fullmatch("[a-f0-9]{32}", m["chat"]) and re.fullmatch("[a-f0-9-]{32,36}", m["turn"])))
    require(len(json.dumps(data, ensure_ascii=False, indent=2).encode()) <= FILE_LIMIT)


def restrict(data):
    """Join the two restriction signals after validation, including older v2 files.

    source carries verification for legacy readers. Category can tighten it.
    Only the explicit confirm operation may release a tentative record.
    """
    for key, meta in data.get("meta", {}).items():
        if meta["category"] == "inference":
            data["items"][key]["source"] = "inferred"


def decode(text, scope):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj
    data = json.loads(text, object_pairs_hook=unique)
    require(type(data) is dict)
    validate(data, scope)
    restrict(data)
    return data

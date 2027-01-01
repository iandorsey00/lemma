"""Pure format checks pinned against the reviewed application in rehearse.py.
Never load code from an account, archive or installation.
"""
import datetime
import json
import re

KINDS = {"project", "interest", "preference", "relationship", "fact"}
MAX_ITEMS = 50
MAX_BYTES = 4096


def valid_text(text):
    return (
        isinstance(text, str)
        and text.isprintable()
        and text.strip()
        and len(text.encode()) <= 512
    )


def validate_legacy(data):
    if not isinstance(data, dict) or set(data) != {"revision", "items"}:
        raise ValueError("Unexpected memory format.")
    if len(json.dumps(data, ensure_ascii=False, indent=2).encode()) > 32768:
        raise ValueError("Memory file too large.")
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
    if (
        len(items) > MAX_ITEMS
        or sum(len(v["text"].encode()) for v in items.values()) > MAX_BYTES
    ):
        raise ValueError("Memory full. Review /memories and forget an item first.")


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
    validate_legacy(dict(items=data["items"], revision=data["revision"]))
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
    require(len(json.dumps(data, ensure_ascii=False, indent=2).encode()) <= 131072)


def decode(text, scope):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj
    data = json.loads(text, object_pairs_hook=unique)
    require(type(data) is dict)
    validate(data, scope)
    return data

"""Explicit, bounded preferences outside the project. No model-driven writes."""

import fcntl
import json
import os
import re
import stat
import tempfile

import conversation

KINDS = {"project", "interest", "preference", "relationship", "fact"}
COMMANDS = {
    "/classify",
    "/remember",
    "/remember-docs",
    "/memories",
    "/correct",
    "/forget",
}
MAX_ITEMS = 50
MAX_BYTES = 4096


def valid_text(text):
    return (
        isinstance(text, str)
        and text.isprintable()
        and text.strip()
        and len(text.encode()) <= 512
    )


def validate(data):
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
            or set(item) not in ({"text", "docs"}, {"text", "docs", "kind"})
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


def category(item):
    """A narrow hint for older entries. Never persist an inferred category."""
    if "kind" in item:
        return item["kind"], "user"
    text = item["text"].strip().casefold()
    if re.match(r"^(i prefer |my preference is |我偏好|我更喜欢)", text):
        return "preference", "inferred"
    if re.match(r"^(i enjoy |i am interested in |我对.*感兴趣)", text):
        return "interest", "inferred"
    if re.fullmatch(r".{1,100} is my (?:[a-z-]+ ){0,6}project[.!]?", text):
        return "project", "inferred"
    return "unclassified", "unknown"


def records(items, research=False):
    result = []
    for item in items:
        if research and not item["docs"]:
            continue
        kind, origin = category(item)
        result.append(
            dict(text=item["text"], source="user", kind=kind, category_source=origin)
        )
    return result


def private(info):
    return info.st_uid == os.getuid() and not info.st_mode & 0o077


class Memory:
    def __init__(self, scope):
        if scope not in ("personal", "work"):
            raise ValueError("Unknown memory scope.")
        self.root = conversation.PROFILE.parent
        conversation.check_parent(self.root)
        self.path = self.root / f"memory-{scope}.json"

    def load(self):
        conversation.check_parent(self.root)
        try:
            info = self.root.lstat()
        except FileNotFoundError:
            return {"revision": 0, "items": {}}
        if not stat.S_ISDIR(info.st_mode) or not private(info):
            raise ValueError("Memory requires an owner-only Lemma directory.")
        try:
            info = self.path.lstat()
        except FileNotFoundError:
            return {"revision": 0, "items": {}}
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not private(info):
            raise ValueError("Memory requires a private regular file.")
        data = json.loads(conversation.preference(self.path, 32768))
        validate(data)
        return data

    def run(self, command, rest):
        if command not in COMMANDS:
            raise ValueError("Unknown memory command.")
        if command == "/memories":
            items = self.load()["items"]
            return (
                "\n".join(
                    f"{key} [{'chat + docs' if v['docs'] else 'chat'}] {v['text']} ({category(v)[0]}, {category(v)[1]})"
                    for key, v in items.items()
                )
                or "No saved memories."
            )
        conversation.check_parent(self.root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Lock the directory so replacing the JSON inode cannot bypass the lock.
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            data = self.load()
            items = data["items"]
            data["revision"] += 1
            if command in ("/remember", "/remember-docs"):
                key = str(data["revision"])
                label, sep, body = rest.strip().partition(":")
                typed = sep and label in KINDS
                items[key] = {
                    "text": body.strip() if typed else rest.strip(),
                    "docs": command == "/remember-docs",
                }
                if typed:
                    items[key]["kind"] = label
                message = f"Saved {key} for " + (
                    "chat and research." if items[key]["docs"] else "chat only."
                )
            else:
                key, _, text = rest.strip().partition(" ")
                if key not in items:
                    raise ValueError("Unknown ID. Check /memories.")
                if command == "/classify":
                    if text.strip() not in KINDS:
                        raise ValueError(
                            "Use /classify ID and one of " + ", ".join(sorted(KINDS))
                        )
                    items[key]["kind"] = text.strip()
                    message = f"Classified {key} as {text.strip()}."
                elif command == "/forget":
                    if text:
                        raise ValueError("Use /forget ID.")
                    del items[key]
                    message = f"Forgot {key}."
                else:
                    items[key]["text"] = text.strip()
                    message = f"Updated {key}. Sharing unchanged."
            if command != "/forget" and not valid_text(items[key]["text"]):
                raise ValueError("Enter one printable line of 1–512 UTF-8 bytes.")
            validate(data)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=self.root, prefix=".memory-", delete=False
            ) as tmp:
                try:
                    json.dump(data, tmp, ensure_ascii=False, indent=2)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                except BaseException:
                    os.unlink(tmp.name)
                    raise
            try:
                os.replace(tmp.name, self.path)
            finally:
                if os.path.exists(tmp.name):
                    os.unlink(tmp.name)
            return message
        finally:
            os.close(fd)

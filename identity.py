"""Per-account assistant settings. Only trusted controller code chooses the root."""
from contextvars import ContextVar
from dataclasses import dataclass
import json
import os
from pathlib import Path
import stat
import unicodedata


@dataclass(frozen=True)
class Identity:
    name: str = "Assistant"
    personality: str = "friendly"

    language: str = "auto"
    showMark: bool = False

    def instruction(self):
        tone = {
            "friendly": "Be warm, conversational and direct.",
            "concise": "Lead with the answer. Keep explanations brief.",
            "analytical": "Explain tradeoffs and identify the strongest counterargument.",
        }[self.personality]
        return f"Your assistant name is {self.name}. {tone}"


ACTIVE_IDENTITY = ContextVar("identity", default=Identity())


def check_parent(root):
    # ~/.config may be shared for reading, never for writing.
    if root.parent.name == ".config":
        try:
            fd = private_directory(None, root.parent)
        except FileNotFoundError:
            return
        os.close(fd)


def private_directory(parent, name):
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    info = os.fstat(fd)
    if info.st_uid != os.geteuid() or info.st_mode & 0o022:
        os.close(fd)
        raise PermissionError("Unsafe settings directory")
    return fd


def unique_fields(items):
    if len(dict(items)) != len(items):
        raise ValueError("Duplicate setting")
    return dict(items)


def load_identity(root: Path, scope="personal"):
    if scope not in ("personal", "work"):
        raise ValueError("Unknown scope")
    dirs = []
    try:
        check_parent(root)
        dirs.append(private_directory(None, root))
        if os.fstat(dirs[-1]).st_mode & 0o077:
            raise PermissionError("Assistant directory must be private")
        dirs.append(private_directory(dirs[-1], "settings"))
        if os.fstat(dirs[-1]).st_mode & 0o077:
            raise PermissionError("Settings directory must be private")
        fd = os.open(scope + ".json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=dirs[-1])
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                    info.st_uid != os.geteuid() or info.st_mode & 0o077):
                raise PermissionError("Unsafe settings file")
            data = file.read(1025)
    except FileNotFoundError:
        return Identity()
    finally:
        for fd in reversed(dirs):
            os.close(fd)
    if len(data) > 1024:
        raise ValueError("Settings exceed 1024 bytes")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise ValueError("Invalid settings JSON") from None
    if not isinstance(obj, dict) or set(obj) - {"name", "personality", "language", "showMark"}:
        raise ValueError("Unknown assistant setting")
    result = Identity(**obj)
    name = result.name
    if (not isinstance(name, str) or not 1 <= len(name) <= 32 or
            not name[0].isalpha() or name != name.strip() or
            any(not (c.isalpha() or c.isdecimal() or c in " -" or
                     unicodedata.category(c) in ("Mc", "Mn")) for c in name)):
        raise ValueError("Invalid assistant name")
    if result.personality not in ("friendly", "concise", "analytical"):
        raise ValueError("Unknown personality")
    if result.language not in ("auto", "en", "zh-Hans") or type(result.showMark) is not bool:
        raise ValueError("Unknown instance preference")
    return result


def personal_logo(root: Path):
    """Optional fixed PNG, never a user-supplied path or executable plugin."""
    if not load_identity(root).showMark:
        return None
    dirs = []
    try:
        dirs.append(private_directory(None, root))
        dirs.append(private_directory(dirs[-1], "settings"))
        if any(os.fstat(fd).st_mode & 0o077 for fd in dirs):
            return None
        fd = os.open("logo.png", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirs[-1])
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > 1048576):
                return None
            data = file.read(1048577)
            if (24 <= len(data) <= 1048576 and data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                    and all(0 < int.from_bytes(data[i:i+4],"big") <= 1024 for i in (16,20))):
                return data
    except OSError:
        return None
    finally:
        for fd in reversed(dirs):
            os.close(fd)

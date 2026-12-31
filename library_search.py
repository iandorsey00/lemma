"""Session-only, scoped document search. No persisted paths or vectors."""

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import stat
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile
import zlib
import unicodedata

from documents import FORMATS, chunks

MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_CHUNKS = 5000
EMBED = "qwen3-embedding:0.6b"
FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY


@dataclass(frozen=True)
class Passage:
    name: str
    location: str
    text: str

    @property
    def source(self):
        return f"{self.name} · {self.location}"


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def collect(fd, recursive=False, excludes=(), *, private_text=False):
    excludes = {key(n) for n in excludes}
    passages, skipped, names = [], [], []
    device = os.fstat(fd).st_dev
    total = visited = 0

    def walk(parent, prefix, depth):
        nonlocal total, visited
        with os.scandir(parent) as children:
            items = []
            for child in children:
                visited += 1
                if visited > 5000:
                    raise ValueError("Over 5,000 entries. Choose a smaller folder.")
                items.append(child.name)
        for name in sorted(items):
            path = prefix + name
            if (
                name.startswith(".")
                or not name.isprintable()
                or key(name) in excludes
                or name in ("node_modules", "__pycache__")
            ):
                continue
            ext = Path(name).suffix.lower()
            try:
                info = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if info.st_dev != device or getattr(info, "st_flags", 0) & 0x8000:
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if recursive:
                        if depth >= 8:
                            skipped.append(path + " (depth limit)")
                            continue
                        sub = os.open(name, FLAGS | os.O_DIRECTORY, dir_fd=parent)
                        try:
                            if os.path.samestat(os.fstat(sub), info):
                                walk(sub, path + "/", depth + 1)
                        finally:
                            os.close(sub)
                    continue
                if (
                    ext not in FORMATS
                    or not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                ):
                    continue
                if private_text and (ext not in {".txt", ".md"} or
                                     info.st_uid != os.geteuid() or info.st_mode & 0o077):
                    continue
                if info.st_size > MAX_FILE:
                    skipped.append(path + " (over 8 MiB)")
                    continue
                if total + info.st_size > MAX_TOTAL or len(names) >= 250:
                    raise OverflowError("Choose a smaller folder (250 files, 32 MiB).")
                with os.fdopen(os.open(name, FLAGS, dir_fd=parent), "rb") as f:
                    current = os.fstat(f.fileno())
                    if (
                        not os.path.samestat(current, info)
                        or current.st_nlink != 1
                        or current.st_size != info.st_size
                    ):
                        raise ValueError("Changed file.")
                    data = f.read(info.st_size + 1)
                    if len(data) != info.st_size:
                        raise ValueError("Changed file.")
                total += len(data)
                names.append(path)
                batch = []
                for location, text in chunks(ext, data):
                    if len(passages) + len(batch) >= MAX_CHUNKS:
                        raise OverflowError("Over 5,000 passages. Narrow the folder.")
                    batch.append(Passage(path, location, text))
                if not batch:
                    skipped.append(path + " (no text)")
                passages.extend(batch)
            except (
                OSError,
                ValueError,
                ParseError,
                BadZipFile,
                RuntimeError,
                zlib.error,
            ) as exc:
                reason = (
                    "install Poppler"
                    if getattr(exc, "filename", "") == "/opt/homebrew/bin/pdftotext"
                    else type(exc).__name__
                )
                skipped.append(f"{path} ({reason})")

    walk(fd, "", 0)
    return passages, skipped, names


def normalize(vector):
    if len(vector) != 1024 or not all(math.isfinite(v) for v in vector):
        raise ValueError("Invalid embedding.")
    norm = math.hypot(*vector)
    if not norm:
        raise ValueError("Empty embedding.")
    return [v / norm for v in vector]


def vectors(request, texts):
    for i in range(0, len(texts), 16):
        batch = texts[i : i + 16]
        result = request("embed", dict(model=EMBED, input=batch, truncate=False))[
            "embeddings"
        ]
        if len(result) != len(batch):
            raise ValueError("Incomplete embeddings.")
        for v in result:
            yield normalize(v)


class Index:
    def __init__(self, passages, request=None):
        self.passages = passages
        self.request = request
        self.cache = None

    def named_document(self, question):
        """Prefer an unambiguous name or a unique roadmap/README alias."""
        q = key(question)
        names = {p.name for p in self.passages}

        def mentioned(name):
            return re.search(
                r"(?<![\w./-])" + re.escape(key(name)) + r"(?![\w/-]|\.\w)", q
            )

        matches = {n for n in names if mentioned(n) or mentioned(Path(n).name)}
        if not matches:
            matches = {
                n
                for n in names
                if key(Path(n).stem) in {"roadmap", "readme"}
                and (
                    mentioned(Path(n).stem)
                    or (key(Path(n).stem) == "roadmap" and "路线图" in q)
                )
            }
        return (
            [p for p in self.passages if p.name in matches] if len(matches) == 1 else []
        )

    def rank(self, question, limit=5):
        q = key(question.strip())
        if not q or len(q.encode()) > 1000:
            raise ValueError("Enter a short question.")
        words = set(re.findall(r"\w+", q)) - set(
            "a an in of to the is it what are which and do for".split()
        )
        scores = []
        for p in self.passages:
            title, body = key(p.name), key(p.text)
            terms = set(re.findall(r"\w+", body))
            score = 5 * (q in body) + 3 * (q in title) + len(words & terms)
            score += sum(0.5 for w in words if w in title)
            if re.search(r"[一-鿿]", q):
                pairs = {
                    q[i : i + 2]
                    for i in range(len(q) - 1)
                    if re.fullmatch("[一-鿿]{2}", q[i : i + 2])
                }
                score += sum(pair in body or pair in title for pair in pairs)
            scores.append(score)
        if self.request and scores:
            if self.cache is None:
                self.cache = list(
                    vectors(
                        self.request, [p.name + "\n" + p.text for p in self.passages]
                    )
                )
            query = next(
                vectors(
                    self.request,
                    ["Instruct: Retrieve relevant passages\nQuery: " + question],
                )
            )
            scores = [
                s / (s + 3) + sum(x * y for x, y in zip(query, v))
                for s, v in zip(scores, self.cache)
            ]
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        return [self.passages[i] for i in order if scores[i] > 0][:limit]

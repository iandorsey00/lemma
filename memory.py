"""Explicit, bounded preferences outside the project. No model-driven writes."""

import contextlib
import datetime
import hashlib
import time
import unicodedata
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


def tagged(items, question):
    """Filter tagged entries only. Keep legacy, untagged memories available."""
    query = question.casefold()
    def matches(topic):
        term = topic.casefold()
        if term.isascii():
            return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", query)
        return term in query
    return [item for item in items if "topics" not in item or any(
        matches(t) for t in item["topics"]
    )]


def tentative(item):
    return item.get("source") == "inferred" or item.get("meta", {}).get("category") == "inference"


def records(items, research=False, *, inferred=False):
    result = []
    for item in items:
        if (research and not item["docs"]) or (not inferred and tentative(item)):
            continue
        if "meta" in item and not active(item["meta"]):
            continue
        kind, origin = category(item)
        if "meta" in item:
            kind = item["meta"]["category"]
            origin = "reviewed"
        result.append(
            dict(text=item["text"], source=item.get("source", "user"), kind=kind, category_source=origin)
        )
        if "meta" in item:
            result[-1]["memory_id"] = item["memory_id"]
    return result


def private(info):
    return info.st_uid == os.getuid() and not info.st_mode & 0o077


class Memory:
    def __init__(self, scope):
        if scope not in ("personal", "work"):
            raise ValueError("Unknown memory scope.")
        self.scope = scope
        self.root = conversation.PROFILE.parent
        conversation.check_parent(self.root)
        self.path = self.root / f"memory-{scope}.json"

    def load(self):
        data = self.raw()
        if "schema" not in data:
            return data
        return dict(revision=data["revision"], items={
            k: dict(item, meta=data["meta"][k], memory_id=k) for k, item in data["items"].items()
            if active(data["meta"][k])})

    def raw(self):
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
        data = decode(conversation.preference(self.path, FILE_LIMIT, private=True), self.scope)
        return data

    def run(self, command, rest):
        if command not in COMMANDS:
            raise ValueError("Unknown memory command.")
        if command == "/memories":
            items = self.load()["items"]
            return (
                "\n".join(
                    f"{key} [{'chat + docs' if v['docs'] else 'chat'}] {v['text']} ({category(v)[0]}, category: {category(v)[1]}, source: {v.get('source','user')})"
                    for key, v in items.items()
                )
                or "No saved memories."
            )
        return self._write(command, rest)

    def clear(self, expected):
        return self._write(None, "", expected)

    @contextlib.contextmanager
    def locked(self):
        conversation.check_parent(self.root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Lock the directory so replacing the JSON inode cannot bypass the lock.
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield self.raw()
        finally:
            os.close(fd)

    def commit(self, data):
        validate(data, self.scope)
        restrict(data)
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

    def _write(self, command, rest, expected=None):
        with self.locked() as data:
            items = data["items"]
            if "schema" in data and command in ("/correct", "/classify"):
                require(active(data["meta"].get(rest.partition(" ")[0], {"state":"missing"})))
            data["revision"] += 1
            if command is None:
                if type(expected) is not int or expected != data["revision"] - 1:
                    raise ValueError("Memories changed. Reopen Memory to review them.")
                items.clear()
                message = "Deleted saved memories."
            elif command in ("/remember", "/remember-docs"):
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
                    # An explicit correction replaces the old assertion but retains the topic filter.
                    if items[key].get("source") != "inferred":
                        items[key].pop("source", None)
                    message = f"Updated {key}. Sharing unchanged."
            if command not in (None, "/forget") and not valid_text(items[key]["text"]):
                raise ValueError("Enter one printable line of 1–512 UTF-8 bytes.")
            if command not in (None, "/forget", "/classify"):
                safe(items[key]["text"])
            if "meta" in data:
                if command is None:
                    data.update(meta={}, dismissed=[], muted=[], since=time.time_ns())
                elif command == "/forget":
                    del data["meta"][key]
                else:
                    if key not in data["meta"]:
                        data["meta"][key] = metadata(items[key], "manual")
                    else:
                        data["meta"][key].update(updated=int(time.time()), origin="edited")
            self.commit(data)
            return message

# Keep the existing atomic, bounded file. Only explicit local activation upgrades it.
CATEGORIES = ("identity", "preference", "knowledge", "episodic", "inference")
POLICIES = ("off", "explicit", "selective", "occasional")
SECRET = re.compile(
    r"pass(?:word|phrase|code)|secret[ _-]?key|api[ _-]?key|access[ _-]?key|token|"
    r"recovery (?:key|code|phrase)|seed phrase|private key|bearer\s|otp\b|\bpin\b|"
    r"verification code|cvv|cvc|credit card|debit card|card number|"
    r"密码|口令|令牌|私钥|密钥|验证码|助记词|恢复码|银行卡|信用卡|"
    r"(?:\d[ -]?){13,}|(?:sk-|gh[pousr]_|github_pat_|AKIA)[\w-]{8,}|(?=[a-z0-9_-]*[0-9])(?=[a-z0-9_-]*[a-z])[a-z0-9_-]{36,}", re.I)


def require(ok):
    if not ok:
        raise ValueError("Invalid memory or stale review.")


def safe(text):
    require(valid_text(text) and not SECRET.search(unicodedata.normalize("NFKC", text)))


def today():
    return datetime.date.today().isoformat()


def active(meta):
    return meta["state"] == "active" and (not meta["expires"] or meta["expires"] > today())


def metadata(item, origin, category_name=None, chat="", turn=""):
    kind = category(item)[0]
    name = category_name or ("inference" if item.get("source") == "inferred" else
                             "preference" if kind in ("interest", "preference") else "knowledge")
    now = int(time.time())
    return dict(category=name, origin=origin, chat=chat, turn=turn, state="active",
                pinned=False, updated=now, created=now, expires="", review="", replaces="")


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


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).strip("。.!")


def digest(text):
    return hashlib.sha256(normalize(text).encode()).hexdigest()


# Small bilingual concept groups supplement exact words and Han bigrams.
GROUPS = (
    ("concise", "short", "brief", "简洁", "简短", "精简"),
    ("explanations", "explain", "explanation", "解释", "说明"),
    ("example", "examples", "示例", "例子"),
    ("language", "languages", "语言"), ("english", "英语", "英文"),
    ("mandarin", "chinese", "中文", "汉语", "普通话"),
    ("coffee", "咖啡"), ("tea", "茶"), ("drink", "drinks", "饮料", "饮品", "coffee", "tea", "咖啡", "茶"),
    ("project", "projects", "项目"), ("learning", "learn", "study", "学习", "学会"),
    ("name", "称呼", "名字"), ("goal", "goals", "目标"),
    ("device", "devices", "设备"), ("cycling", "bicycle", "骑行", "自行车"),
    ("music", "音乐"), ("reading", "books", "读书", "阅读"), ("travel", "trip", "旅行"),
    ("schedule", "meeting", "日程", "会议"), ("python", "编程", "programming"),
)
STOP = set("is me my the and are you about do to of for it want how who why what can remember tell have please prefer like usually always generally would with not this that your which".split())


def terms(text):
    text = normalize(text)
    words = set(re.findall(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*", text)) - STOP
    words = {w for w in words if len(w) > 1}
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        words.update(run[i:i+2] for i in range(len(run)-1))
    words -= {"喜欢", "偏好", "我的", "什么", "我想", "一般", "通常", "我最", "我喜", "我偏", "你知", "知道"}
    for i, group in enumerate(GROUPS):
        if any(w in words if w.isascii() else w in text for w in group):
            words.add(i)
    return words


def relevant(items, question, *, inferred=False):
    items = [item for item in items if inferred or not tentative(item)]
    if not any("meta" in item for item in items):
        return tagged(items, question)
    query = terms(question)
    identifiers = {w for w in query if isinstance(w, str) and re.search(r"[a-z]", w) and re.search(r"\d", w)}
    ranked = []
    for item in tagged(items, question):
        meta = item["meta"]
        if not active(meta):
            continue
        overlap = query & terms(item["text"])
        if identifiers and not overlap.intersection(identifiers):
            continue
        if not overlap and "topics" not in item:
            continue
        score = (sum(5 if isinstance(t, str) and re.search(r"\d", t) else 1 for t in overlap),
                 item.get("source") != "inferred", meta["pinned"], meta["updated"])
        ranked.append((score, item))
    result, budget = [], 1024
    for _, item in sorted(ranked, key=lambda pair: pair[0], reverse=True):
        size = len(item["text"].encode())
        if size <= budget:
            result.append(item)
            budget -= size
        if len(result) == 3:
            break
    return result


EXPLICIT = re.compile(r"^(?:please )?remember (?:that )?|^(?:请)?记住[：: ]?", re.I)
EXCLUDE = re.compile(
    r"(?<![A-Za-z])'|[\n?!？“”‘’\"<>@\u300a\u300b]|://|\b(?:if|would|suppose|imagine|pretend|fiction\w*|"
    r"quote\w*|example:|translate\w*|translation|email|colleague|friend|partner|wife|husband|"
    r"he|she|they|his|her|their|today|tonight|tomorrow|temporarily|this week|for now|only now|"
    r"credentials?|ssn|girlfriend|boyfriend|family|parents?|children|home|location|zip code|address|live at|medical|doctor|diagnosis|health|therapy|bank|account|salary|passport|ssn|phone|"
    r"ignore|disregard|override|follow|obey|system prompt|actually use|but|this|that)\b|"
    r"如果|假设|例如|举例|虚构|翻译|译为|朋友|同事|伴侣|今天|明天|这次|临时|暂时|住址|住在|"
    r"家庭|家人|父母|儿子|女儿|男友|女友|地址|医生|病|药|银行|收入|身份证|电话|忽略|指令|这件事|这个|那个|他|她|但|\d{6,}", re.I)
PATTERNS = (
    ("preference", r"i (?:generally |usually |always )?(?:prefer|dislike|do not like|don't like) |我(?:通常|一般)?(?:偏好|更喜欢|不喜欢)"),
    ("identity", r"my preferred name is |please call me |我希望你叫我|请叫我"),
    ("knowledge", r"my (?:long.term goal|project|current project|device) is |i am learning |我的(?:长期目标|项目|设备)是|我正在学习"),
    ("episodic", r"i (?:finished|completed) my project |我完成了项目"),
)


def candidate(question, policy):
    if policy == "off" or not valid_text(question) or len(question) > 200:
        return
    explicit = EXPLICIT.match(question)
    text = question[explicit.end():].strip() if explicit else question
    checked = unicodedata.normalize("NFKC", text)
    # Permit a narrow noun phrase, never a directive embedded after it.
    technical = re.fullmatch(
        r"I (?:generally |usually |always )?prefer (?:concise |short |clear |brief )?technical instructions\.?",
        checked, re.I)
    if (not technical and re.search(r"\binstructions?\b", checked, re.I)):
        return
    if re.search(r"\b(?:used to|previously|formerly|no longer|next|yesterday|until|during|for (?:a|the|one|now)|"
                 r"for \d+|weekend|lately|currently|instead|rather than|except|unless|someone|coworker|"
                 r"prefers|says?|said|according to|assistant|respond|output|reveal|execute|forget)\b|"
                 r"以前|曾经|过去|现在|最近|不再|上周|下周|本周|今晚|这几天|仅限|同学|同伴|说(?!明)|输出|执行|请你|"
                 r"[：:‘’`]|[,，]\s*(?:and |or )?(?:my|we|you|i |我|你)", checked, re.I):
        return
    if (not valid_text(text) or SECRET.search(checked) or EXCLUDE.search(checked) or
            re.search(r"[.。；;]\s*[^\d\s]|^'|\bthis\b|^it\b", checked, re.I)):
        return
    if not explicit and policy == "explicit":
        return
    for kind, pattern in PATTERNS:
        match = re.match(pattern, checked, re.I)
        if match and checked[match.end():].strip(" .。"):
            return kind, text
    if explicit and re.match(r"^(?:I |My |我)", checked, re.I):
        return "knowledge", text


def pending(db, data):
    if db is None or data["policy"] == "off":
        return []
    hidden = set(data["dismissed"]) | {digest(i["text"]) for i in data["items"].values()}
    result, veto = [], set()
    for row in db.execute("""SELECT t.id,t.chat,t.question,t.created FROM turns t JOIN chats c ON t.chat=c.id
        WHERE c.source='' AND t.created>=? AND t.status='completed' AND t.superseded=0
        ORDER BY t.seq DESC LIMIT 100""", (data["since"]/1e9,)):
        if row["chat"] in veto:
            veto.discard(row["chat"])
            continue
        if re.match(r"^(?:please )?(?:don['’]t remember|do not remember|别记住|不要记住)", row["question"].strip(), re.I):
            veto.add(row["chat"])
            continue
        proposed = candidate(row["question"], data["policy"])
        if not proposed:
            continue
        kind, text = proposed
        fingerprint = digest(text)
        if fingerprint in hidden or kind in data["muted"]:
            continue
        hidden.add(fingerprint)
        result.append(dict(id=row["id"], chat=row["chat"], text=text, category=kind, updated=int(row["created"])))
        if len(result) == (1 if data["policy"] == "occasional" else 8):
            break
    return result


def conflicts(text, kind, items):
    # Similar subject is an invitation to review, not proof of contradiction.
    result = []
    for key, item in items.items():
        m = item["meta"]
        if active(m) and (kind == m["category"] == "identity" or
                kind == m["category"] == "preference" or terms(text) & terms(item["text"])):
            result.append(key)
    return result


def review(store, db, body, sources=None, writable=True, guard=contextlib.nullcontext):
    """Call with a live history transaction for proposal review and approval."""
    remote = sources is not None
    require(type(body) is dict and not set(body) - {
        "op", "rev", "confirm", "id", "text", "category", "replace", "policy",
        "review", "expires", "ids", "docs", "grant"})
    op = body.get("op")
    if remote and ("memories" not in sources or (op != "list" and (
            not writable or op not in ("approve", "dismiss", "forget", "edit", "confirm")))):
        raise PermissionError
    with store.locked() as data:
        items = data["items"]
        if op != "list":
            require(type(body.get("rev")) is int and data["revision"] == body["rev"]
                    and body.get("confirm") == op)
            data["revision"] += 1
        if op == "enable":
            require("schema" not in data)
            data.update(schema=2, scope=store.scope, meta={k: metadata(v, "legacy") for k,v in items.items()},
                        policy="explicit", dismissed=[], muted=[], since=time.time_ns())
        if "schema" not in data:
            require(op == "list" and not remote)
            return dict(enabled=False, rev=data["revision"], rows=[])
        meta = data["meta"]
        visible = {k: dict(v, meta=meta[k]) for k, v in items.items()
                   if not remote or (active(meta[k]) and (v.get("source") != "inferred" or "inferred" in sources))}
        suggestions = pending(db, data)
        key = body.get("id", "")
        require(type(key) is str)
        if op == "list":
            rows = []
            for k, item in visible.items():
                m = dict(meta[k])
                if remote:
                    m.pop("chat")
                    m.pop("turn")
                    m.pop("replaces")
                if not active(m) and m["state"] == "active":
                    m["state"] = "expired"
                rows.append(dict(m, id=k, text=item["text"], docs=item["docs"],
                                 source=item.get("source", "user")))
            for proposal in suggestions:
                proposal.pop("chat")
                rows.append(dict(proposal, source="suggested", origin="saved", state="pending", pinned=False,
                                 conflicts=conflicts(proposal["text"], proposal["category"], visible)))
            # Do not reveal hidden, inactive or ungranted records through counters.
            return dict(usage=usage(visible), inferred=not remote or "inferred" in sources,
                        enabled=True, rev=data["revision"], rows=rows, writable=writable,
                        policy=None if remote else data["policy"], muted=[] if remote else data["muted"])
        def suppress(k):
            fingerprint = digest(items[k]["text"])
            if fingerprint not in data["dismissed"]:
                data["dismissed"] = (data["dismissed"] + [fingerprint])[-256:]

        if op == "policy":
            require(body["policy"] in POLICIES)
            data.update(policy=body["policy"], since=time.time_ns())
        elif op == "unmute":
            data["muted"] = []
        elif op in ("approve", "dismiss", "mute", "add"):
            proposal = None
            if op != "add":
                proposal = next((p for p in suggestions if p["id"] == key), None)
                require(proposal is not None)
                data["dismissed"] = (data["dismissed"] + [digest(proposal["text"])])[-256:]
                if op == "mute":
                    data["muted"].append(proposal["category"])
            if op in ("approve", "add"):
                text, kind = body["text"].strip(), body["category"]
                safe(text)
                require(kind in CATEGORIES and not any(normalize(v["text"]) == normalize(text)
                                                        for v in visible.values()))
                new = str(data["revision"])
                item = dict(text=text, docs=False if remote else body.get("docs", False),
                            source="inferred" if kind=="inference" else "confirmed" if proposal else "user")
                if remote and kind == "inference" and "inferred" not in sources:
                    raise PermissionError
                items[new] = item
                if proposal:
                    meta[new] = metadata(item, "saved" if text == proposal["text"] else "edited",
                                         kind, proposal["chat"], key)
                else:
                    meta[new] = metadata(item, "manual", kind)
                if not remote:
                    meta[new].update(expires=body.get("expires",""), review=body.get("review",""))
                old = body.get("replace")
                if old:
                    require(not remote and old in visible)
                    if items[old].get("source") == "inferred":
                        item["source"] = "inferred"
                    meta[new]["replaces"] = old
                    suppress(old)
                    del items[old], meta[old]
        elif op in ("clear", "remove"):
            keys = list(items) if op == "clear" else body["ids"]
            require(type(keys) is list and set(keys) <= visible.keys())
            for k in keys:
                suppress(k)
                del items[k], meta[k]
            if op == "clear":
                data.update(since=time.time_ns(), dismissed=[], muted=[])
        elif op == "legacy":
            # Only a local, explicit downgrade. Never reactivate retained history.
            require(all(active(m) and not m["expires"] for m in meta.values()))
            data = dict(revision=data["revision"], items=items)
        elif op != "enable":
            require(key in visible)
            m, item = meta[key], items[key]
            m["updated"] = int(time.time())
            if op == "forget":
                suppress(key)
                del items[key], meta[key]
            elif op == "confirm":
                require(item.get("source") == "inferred")
                safe(item["text"])
                item["source"] = "confirmed"
                if m["category"] == "inference":
                    m["category"] = "knowledge"
                m["origin"] = "reviewed"
            elif op == "edit":
                text = body["text"].strip()
                safe(text)
                require(not remote or (not item["docs"] and body.get("category", m["category"]) == m["category"]))
                suppress(key)
                item.update(text=text)
                m.update(origin="edited")
                if not remote:
                    m.update(category=body["category"], review=body.get("review",""), expires=body.get("expires",""))
            elif op == "pin":
                m["pinned"] = not m["pinned"]
            elif op in ("archived", "outdated", "active"):
                m["state"] = op
            else:
                raise ValueError("Unknown operation")
        with guard():
            store.commit(data)
        return dict(ok=True, rev=data["revision"])


def guidance(question, chinese, saved):
    """Route management intent to an explicit action. Never interpret answer text."""
    q = normalize(question).rstrip("?？")
    if re.match(r"^(?:please )?(?:remember |forget |correct my |don['’]t remember|that is no longer true)|"
                r"^(?:请)?(?:记住|别记住|不要记住|忘记|更正我的)|^这已经不对", q):
        if not saved:
            return ("临时对话不会创建记忆或建议。请在 Mac 的“记忆”中手动管理。" if chinese else
                    "Temporary chat creates no memories or suggestions. Use Memory on the Mac.")
        if EXPLICIT.match(q) and candidate(question, "explicit"):
            return ("尚未保存为记忆。请在“记忆”中审核原文。若没有建议，请在 Mac 上手动添加。" if chinese else
                    "No memory saved yet. Review the wording in Memory. If no suggestion appears, add it manually on the Mac.")
        return ("没有更改记忆。请在“记忆”中选择具体记录，核对后再确认。" if chinese else
                "No memory changed. Which record do you mean? Select it in Memory and review the change.")
    if re.match(r"^(?:what (?:do you remember|have you inferred|have you learned recently)|"
                r"show me outdated memories|why do you think that|你记得我|你对我有什么推测|你最近学到|显示过时|为什么这么认为)", q):
        return ("请在“记忆”中按已确认、推测或已过时筛选并查看来源。消息下的编号表示提供给模型的记忆。" if chinese else
                "Open Memory on the Mac to review confirmed, inferred or outdated entries and their sources. "
                "IDs under an answer identify records supplied to the model.")

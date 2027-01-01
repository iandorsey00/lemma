"""Account-local saved chats. No browser-selected paths, scopes or credentials."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys
import threading
import time
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chat_contract as chat
import conversation
import local_intelligence as model
import memory
from identity import ACTIVE_IDENTITY

ROOT = Path.home() / "Library/Application Support/Lemma/Remote"
RIGHTS = ("read", "write", "organize", "delete", "export")
PAGE = 32
# JSON UTF-8 bytes, leaving room for system, evidence, question and output.
HISTORY_BUDGET = {model.CHAT_MODEL: 6000, model.MODEL: 10000}
SOURCE_BUDGET = 3000
SCHEMA = 2
SCHEMAS = {
    1: [
        """CREATE TABLE chats(id TEXT PRIMARY KEY, title TEXT, manual INTEGER DEFAULT 0,
        created REAL, updated REAL, rev INTEGER DEFAULT 1, pinned INTEGER DEFAULT 0,
        archived INTEGER DEFAULT 0, source TEXT, stamp TEXT)""",
        """CREATE TABLE turns(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE,
        chat TEXT REFERENCES chats ON DELETE CASCADE, question TEXT, answer TEXT DEFAULT '',
        status TEXT, model TEXT, created REAL, changed REAL, refs TEXT DEFAULT '[]')""",
        "CREATE INDEX timeline ON turns(chat,seq)",
        "CREATE INDEX recent ON chats(archived,pinned DESC,updated DESC,id)",
        "CREATE TABLE requests(id TEXT PRIMARY KEY, digest TEXT, target TEXT)"
    ],
    2: ["ALTER TABLE turns ADD COLUMN superseded INTEGER NOT NULL DEFAULT 0",
        "CREATE INDEX active ON turns(status) WHERE status='generating'"]
}


def require(ok):
    if not ok:
        raise ValueError("Invalid or stale request")


def fold(value):
    return unicodedata.normalize("NFKC", value).casefold()


def checksum(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def directory(path):
    require(path.absolute() == path.resolve())
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077)


def private(path):
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CREAT | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
            info.st_uid != os.getuid() or info.st_mode & 0o077):
        os.close(fd)
        raise PermissionError
    return os.fdopen(fd, "rb+")


def migrate(path, db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA:
        raise RuntimeError("Newer history format")
    # Backwards-readable extension. 0.9.0 names columns on INSERT and ignores extras.
    extend = SCHEMA >= 2 and not any(row[1] == "preference" for row in db.execute("PRAGMA table_info(chats)"))
    if version == SCHEMA and not extend:
        return
    if version or db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
        backup = path.with_suffix(".before-%d-%s.sqlite" % (version, secrets.token_hex(6)))
        private(backup).close()
        with contextlib.closing(sqlite3.connect(backup)) as copy:
            db.backup(copy)
            require(copy.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
        require(version > 0)
    db.execute("BEGIN IMMEDIATE")
    for level in range(version + 1, SCHEMA + 1):
        for sql in SCHEMAS[level]:
            db.execute(sql)
        db.execute(f"PRAGMA user_version={level}")
    if extend:
        db.execute("ALTER TABLE chats ADD COLUMN preference TEXT NOT NULL DEFAULT 'quality'")
    db.commit()


def snapshot(root, mode, scope="personal"):
    """Only the fingerprint is saved. Changes invalidate the entire dependency chain."""
    if not mode:
        return "", None
    if mode in chat.LIBRARIES:
        index = chat.library(root, mode)
        digest = hashlib.sha256()
        for p in index.passages:
            digest.update(checksum((p.name, p.location, p.text)).encode())
        return digest.hexdigest(), index
    if mode == "profile":
        data = conversation.profile()
        return checksum(data), data
    require(mode in ("memories", "inferred"))
    data = memory.Memory(scope).load()
    if any("meta" in item for item in data["items"].values()):
        # Dismissals and suggestion settings must not invalidate active chats.
        return checksum(data["items"]), None
    return checksum(data), None


def title_for(question):
    text = " ".join(question.split())
    text = re.sub(r"https?://\S+|\S+@\S+|\d{5,}", "…", text, flags=re.I)
    return text[:44]


def recent(db, cid, budget=6000):
    pairs = []
    for q, a in db.execute("""SELECT question,answer FROM turns WHERE chat=? AND
            status='completed' AND superseded=0 ORDER BY seq DESC LIMIT 16""", (cid,)):
        # Two extra bytes cover the outer brackets or the pair separator.
        cost = 2 + len(json.dumps([q, a], ensure_ascii=False).encode())
        if cost > budget:
            if not pairs:
                # Measure after escaping, including quotes, newlines and controls.
                a = a[:budget]
                while a and len(json.dumps([[q, a]], ensure_ascii=False).encode()) > budget:
                    a = a[:len(a)//2]
                if a:
                    pairs.append([q, a])
            break
        pairs.append([q, a])
        budget -= cost
    return pairs[::-1]


def respond(scope, root, mode, stamp, question, history, selected, emit, cancelled, saved=False):
    current, source = snapshot(root, mode, scope)
    require(current == stamp)
    identity = conversation.assistant(scope)
    instruction = memory.guidance(question, identity.language == "zh-Hans", saved)
    if instruction:
        return instruction, []
    stream = model.Stream(emit)
    stream.cancelled = cancelled
    tokens = [(var, var.set(value)) for var, value in (
        (ACTIVE_IDENTITY, identity), (model.ACTIVE_MODEL, selected.name), (model.ACTIVE_PLAN, selected), (model.ACTIVE_STREAM, stream))]
    refs = []
    try:
        if cancelled():
            raise InterruptedError
        if mode in chat.LIBRARIES:
            answer = model.answer(source, question, history, references=refs)
        else:
            payload = dict(question=question, history=history)
            if mode == "profile":
                payload["preferences"] = source
            elif mode:
                payload["saved_memories"] = chat.matching_memories(question, mode == "inferred", scope)
            require(snapshot(root, mode, scope)[0] == stamp)
            system = conversation.prompt(managed=True)
            answer = model.clean_reply(model.chat(system, payload))
            label = "提供给模型的记忆" if identity.language == "zh-Hans" else "Memories supplied"
            ids = getattr(stream, "memory_ids", [])
            if ids:
                refs.append(label + " · " + ", ".join("#"+key for key in ids))
            if mode == "inferred":
                answer = ("未经确认的推测 · " if identity.language == "zh-Hans"
                          else "Unconfirmed inference · ") + answer
        require(snapshot(root, mode, scope)[0] == stamp and answer.strip())
        return model.display(answer), refs
    finally:
        for var, token in reversed(tokens):
            var.reset(token)


class Store:
    def __init__(self, root, scope, rights=None, sources=(), guard=contextlib.nullcontext):
        require(scope in ("work", "personal") and (rights is None or scope == "personal"))
        self.root, self.scope = root, scope
        self.remote = rights is not None
        self.rights = set(RIGHTS if rights is None else rights)
        self.sources = set(chat.CAPABILITIES if rights is None else sources) if scope == "personal" else {"memories", "inferred"}
        self.guard = guard
        self.folder = root / "Conversations"
        self.path = self.folder / (scope + ".sqlite")
        if "read" not in self.rights:
            raise PermissionError
        directory(root)
        directory(self.folder)

    @contextlib.contextmanager
    def connect(self, write=False):
        with private(self.folder / "schema.lock") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for suffix in ("", "-wal", "-shm", "-journal"):
                file = Path(str(self.path) + suffix)
                if not suffix or os.path.lexists(file):
                    private(file).close()
            with contextlib.closing(sqlite3.connect(self.path, timeout=4)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("PRAGMA temp_store=MEMORY")
                migrate(self.path, db)
                # Short bounded transactions, never held during model execution.
                db.row_factory = sqlite3.Row
                db.create_function("fold", 1, fold)
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
                with self.guard():
                    db.commit()

    def allowed(self, row, cache):
        mode = row["source"]
        if not mode:
            return True
        if mode not in self.sources:
            return False
        if mode not in cache:
            try:
                cache[mode] = snapshot(self.root, mode, self.scope)[0]
            except (ValueError, OSError):
                cache[mode] = None
        return row["stamp"] == cache[mode]

    def lookup(self, db, cid):
        require(type(cid) is str)
        row = db.execute("SELECT * FROM chats WHERE id=?", (cid,)).fetchone()
        if not row or (self.remote and not self.allowed(row, {})):
            raise PermissionError
        return row

    @staticmethod
    def info(row):
        info = {key: row[key] for key in ("id", "title", "rev", "pinned", "archived", "updated", "source")}
        info["preference"] = row["preference"] if "preference" in row.keys() else "quality"
        return info

    def listing(self, db, body):
        query = body.get("query", "")
        offset = body.get("offset", 0)
        archived = body.get("archived", False)
        require(type(query) is str and len(query) <= 128 and type(archived) is bool
                and type(offset) is int and 0 <= offset <= 1000000)
        result, cache = [], {}
        for row in db.execute("SELECT * FROM chats WHERE archived=? ORDER BY pinned DESC,updated DESC,id",
                              (archived,)):
            if self.remote and not self.allowed(row, cache):
                continue
            item = self.info(row)
            if query:
                match = db.execute("""SELECT seq,question,answer FROM turns WHERE chat=?
                    AND (instr(fold(question),?) OR instr(fold(answer),?)) ORDER BY seq LIMIT 1""",
                                   (row["id"], fold(query), fold(query))).fetchone()
                if match:
                    content = match["question"] + " " + match["answer"]
                    start = max(0, fold(content).find(fold(query)) - 24)
                    item.update(match=match["seq"], preview=content[start:start+100])
                elif fold(query) not in fold(row["title"]):
                    continue
            if offset:
                offset -= 1
                continue
            if len(result) == PAGE:
                return dict(items=result, more=True)
            result.append(item)
        return dict(items=result, more=False)

    def read(self, db, row, body):
        before, after = body.get("before", 2**63-1), body.get("after", 0)
        require(all(type(x) is int and 0 <= x < 2**63 for x in (before, after)))
        info = self.info(row)
        info["unavailable"] = not self.remote and not self.allowed(row, {})
        if body.get("known") == row["rev"]:
            return info
        rows = db.execute("""SELECT seq,id,question,answer,status,model,created,refs,superseded
            FROM turns WHERE chat=? AND seq<? AND seq>=? ORDER BY seq DESC LIMIT ?""",
                          (row["id"], before, after, PAGE+1)).fetchall()
        info["more"] = len(rows) > PAGE
        info["turns"] = [dict(r, refs=json.loads(r["refs"])) for r in reversed(rows[:PAGE])]
        return info

    def request(self, body, background=False):
        require(type(body) is dict and not set(body).intersection({"scope", "path", "folder", "history", "system"}))
        op = body.get("op")
        right = {"list": "read", "read": "read", "create": "write", "send": "write",
                 "select": "write", "retry": "write", "stop": "write", "rename": "organize", "pin": "organize",
                 "archive": "organize", "delete": "delete", "clear": "delete", "export": "export"}.get(op)
        if right not in self.rights:
            raise PermissionError
        if op in ("send", "retry"):
            return self.submit(body, background)
        cid = body.get("id")
        with self.connect(right not in ("read", "export")) as db:
            if op == "list":
                return self.listing(db, body)
            if op == "create":
                mode = body.get("source", "")
                if type(mode) is not str or (mode and mode not in self.sources):
                    raise PermissionError
                token = self.token(body)
                previous = self.replay(db, token, body)
                if previous:
                    return self.info(self.lookup(db, previous))
                choice = body.get("preference", "quality")
                require(choice in model.MODES)
                stamp = snapshot(self.root, mode, self.scope)[0]
                cid = secrets.token_hex(16)
                now = time.time()
                db.execute("INSERT INTO chats(id,title,created,updated,source,stamp) VALUES(?,?,?,?,?,?)",
                           (cid, "", now, now, mode, stamp))
                if choice != "quality":
                    db.execute("UPDATE chats SET preference=? WHERE id=?", (choice, cid))
                db.execute("INSERT INTO requests VALUES(?,?,?)", (token, checksum(body), cid))
                return self.info(self.lookup(db, cid))
            if op == "clear":
                require(body.get("confirm") == self.scope)
                # Never delete invisible history via a restricted browser.
                cache = {}
                if self.remote and any(not self.allowed(r, cache) for r in db.execute("SELECT * FROM chats")):
                    raise PermissionError
                db.execute("UPDATE requests SET digest=NULL")
                db.execute("DELETE FROM chats")
                return {"ok": True}
            row = self.lookup(db, cid)
            if op == "read":
                self.interrupt_orphan(db, cid)
                return self.read(db, db.execute("SELECT * FROM chats WHERE id=?", (cid,)).fetchone(), body)
            if op == "stop":
                result = db.execute("""UPDATE turns SET status='stopped' WHERE chat=? AND id=?
                                       AND status='generating'""", (cid, body.get("turn")))
                require(result.rowcount == 1)
                self.bump(db, cid)
                return {"ok": True}
            require(row["rev"] == body.get("rev"))
            if op == "export":
                output = [row["title"]]
                for t in db.execute("SELECT * FROM turns WHERE chat=? ORDER BY seq", (cid,)):
                    output.extend([time.strftime("%Y-%m-%d %H:%M", time.localtime(t["created"])),
                                   t["question"], t["status"], t["answer"], *json.loads(t["refs"])])
                return {"text": "\n\n".join(output)}
            if op == "delete":
                require(body.get("confirm") == cid)
                db.execute("UPDATE requests SET digest=NULL WHERE target=?", (cid,))
                db.execute("DELETE FROM chats WHERE id=?", (cid,))
                return {"ok": True}
            if op == "select":
                choice = body.get("preference")
                require(choice in model.MODES)
                db.execute("UPDATE chats SET preference=? WHERE id=?", (choice, cid))
            elif op == "rename":
                title = body.get("title")
                require(type(title) is str and 0 < len(title.strip()) <= 100 and title.isprintable())
                db.execute("UPDATE chats SET title=?,manual=1 WHERE id=?", (title.strip(), cid))
            elif op == "pin":
                db.execute("UPDATE chats SET pinned=1-pinned WHERE id=?", (cid,))
            elif op == "archive":
                db.execute("UPDATE chats SET archived=1-archived WHERE id=?", (cid,))
            self.bump(db, cid)
            return self.info(self.lookup(db, cid))

    @staticmethod
    def token(body):
        token = body.get("token")
        require(type(token) is str and re.fullmatch("[a-f0-9-]{32,36}", token))
        return token

    @staticmethod
    def replay(db, token, body):
        row = db.execute("SELECT * FROM requests WHERE id=?", (token,)).fetchone()
        if row:
            require(row["digest"] == checksum(body))
            return row["target"]

    @staticmethod
    def bump(db, cid):
        db.execute("UPDATE chats SET rev=rev+1,updated=? WHERE id=?", (time.time(), cid))

    def interrupt_orphan(self, db, cid):
        if not db.execute("SELECT 1 FROM turns WHERE chat=? AND status='generating'", (cid,)).fetchone():
            return
        with private(self.folder/"inference.lock") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            db.execute("UPDATE turns SET status='interrupted' WHERE chat=? AND status='generating'", (cid,))
            self.bump(db, cid)

    def submit(self, body, background):
        cid, token = body.get("id"), self.token(body)
        lock = private(self.folder/"inference.lock")
        try:
            with self.connect(True) as db:
                row = self.lookup(db, cid)
                if self.replay(db, token, body):
                    lock.close()
                    return {"id": cid}
                require(row["rev"] == body.get("rev") and self.allowed(row, {}))
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                last = db.execute("SELECT * FROM turns WHERE chat=? ORDER BY seq DESC LIMIT 1", (cid,)).fetchone()
                require(not last or last["status"] != "generating")
                if body["op"] == "retry":
                    require(last is not None)
                    question = last["question"]
                    db.execute("UPDATE turns SET superseded=1 WHERE seq=?", (last["seq"],))
                else:
                    question = chat.ChatEndpoint.question(dict(action="chat", text=body.get("text")))
                require("model" not in body and "preference" not in body)
                history = recent(db, cid, SOURCE_BUDGET if row["source"] else max(HISTORY_BUDGET.values()))
                selected = model.ModelPlan(row["preference"], question, history, row["source"] in chat.LIBRARIES)
                budget = min(selected.context, HISTORY_BUDGET[model.CHAT_MODEL if selected.choice == "quality" else model.MODEL])
                if not row["source"] and budget < max(HISTORY_BUDGET.values()):
                    history = recent(db, cid, budget)
                if conversation.TRANSLATE.search(question) and not conversation.task_parts(question)[1]:
                    # Never translate a truncated prefix of the previous answer.
                    previous = db.execute("""SELECT question,answer FROM turns WHERE chat=? AND status='completed'
                        AND superseded=0 ORDER BY seq DESC LIMIT 1""", (cid,)).fetchone()
                    if previous:
                        history = history[:-1] + [list(previous)]
                now = time.time()
                db.execute("INSERT INTO requests VALUES(?,?,?)", (token, checksum(body), cid))
                db.execute("""INSERT INTO turns(chat,id,question,status,model,created,changed)
                             VALUES(?,?,?,'generating',?,?,?)""", (cid, token, question, selected.name, now, now))
                if not last and not row["manual"]:
                    db.execute("UPDATE chats SET title=? WHERE id=?", (title_for(question), cid))
                self.bump(db, cid)
            args = (lock, row, token, question, history, selected)
            if background:
                threading.Thread(target=self.generate, args=args, daemon=True).start()
            else:
                self.generate(*args)
            return {"id": cid}
        except BaseException:
            lock.close()
            raise

    def generate(self, lock, row, token, question, history, selected):
        cid = row["id"]
        text = ""
        last = 0
        refs = []
        status = "failed"

        def cancelled():
            try:
                with self.connect() as db:
                    return not db.execute("SELECT 1 FROM turns WHERE id=? AND status='generating'",
                                          (token,)).fetchone()
            except Exception:
                return True

        def save(state):
            with self.connect(True) as db:
                result = db.execute("""UPDATE turns SET answer=?,status=?,changed=?,refs=?,model=?
                    WHERE id=? AND status='generating'""", (text, state, time.time(), json.dumps(refs), selected.name, token))
                if result.rowcount != 1:
                    raise InterruptedError
                self.bump(db, cid)

        def emit(piece):
            nonlocal text, last
            text += piece
            require(len(text.encode()) <= 65536)
            if time.monotonic() - last >= .35:
                save("generating")
                last = time.monotonic()

        with lock:
            try:
                text, refs = respond(self.scope, self.root, row["source"], row["stamp"],
                                     question, history, selected, emit, cancelled, saved=True)
                status = "completed"
            except model.Unavailable:
                status = "unavailable"
            except (conversation.TranslationError, conversation.OutputError) as exc:
                status = exc.status
            except model.ContextLimit:
                status = "context_limit"
            except model.Overloaded:
                status = "busy"
            except InterruptedError:
                status = "interrupted"
            except Exception:
                pass
            try:
                save(status)
            except (InterruptedError, PermissionError):
                pass  # Orphan reconciliation handles revoked or interrupted producers.



class Temporary:
    """One volatile job. Only signed browser polls renew an active generation."""
    TTL = 60
    CHECK = 0.5

    def __init__(self, root, slots=None):
        self.slots = slots or threading.BoundedSemaphore(1)
        self.root = root
        self.job = None
        self.lock = threading.Lock()
        self.retired = {}

    def _retire(self, key):
        # Reject delayed starts within the signed request lifetime. No payloads.
        self.retired[key] = time.monotonic() + 60
        if len(self.retired) > 256:
            del self.retired[next(iter(self.retired))]
        if self.job and self.job["key"] == key:
            self.job["disposed"].set()
            self.job.update(answer="", refs=[], stamp=None)
            self.job = None

    def revoke(self, generation):
        with self.lock:
            if self.job and self.job["key"][0] == generation:
                self._retire(self.job["key"])

    def _valid(self, job, guard):
        if self.job is not job:
            return False
        try:
            with guard():
                if time.monotonic() < job["deadline"]:
                    return True
        except Exception:
            pass  # A missing or unreadable grant must also end retention.
        self._retire(job["key"])
        return False

    def _watch(self, job, guard):
        # Check even after inference finishes, or if a client disappears mid-stream.
        while not job["disposed"].wait(self.CHECK):
            with self.lock:
                if not self._valid(job, guard):
                    return

    def request(self, generation, revision, sources, guard, body):
        require(type(body) is dict)
        key = generation, revision, Store.token(body)
        op = body.get("op")
        with self.lock:
            now = time.monotonic()
            self.retired = {k: end for k, end in self.retired.items() if now < end}
            if op in ("stop", "clear"):
                self._retire(key)
                return {"cleared": True} if op == "clear" else dict(status="stopped", answer="", refs=[])
            require(op in ("start", "poll"))
            if key in self.retired:
                raise PermissionError
            if op == "start" and (not self.job or self.job["key"] != key):
                mode = body.get("source", "")
                if mode and mode not in sources:
                    raise PermissionError
                q = chat.ChatEndpoint.question(dict(action="chat", text=body.get("text")))
                stamp = snapshot(self.root, mode)[0]
                require("model" not in body)
                plan = model.ModelPlan(body.get("preference", "quality"), q, documents=mode in chat.LIBRARIES)
                with guard():
                    if self.job:
                        if (self.job["key"][:2] == key[:2] and self.job["status"] == "generating"
                                and now < self.job["deadline"]):
                            raise BlockingIOError
                        self._retire(self.job["key"])
                    self.job = dict(key=key, plan=plan, status="generating", answer="", refs=[], mode=mode,
                                    stamp=stamp, deadline=now+self.TTL, disposed=threading.Event())
                threading.Thread(target=self._watch, args=(self.job, guard), daemon=True).start()
                threading.Thread(target=self.run, args=(self.job, q, guard), daemon=True).start()
            job = self.job
            if not job or job["key"] != key or not self._valid(job, guard):
                raise PermissionError
            try:
                if job["stamp"] != snapshot(self.root, job["mode"])[0]:
                    raise PermissionError
            except Exception:
                self._retire(key)
                raise
            if op == "poll" and job["status"] == "generating":
                job["deadline"] = now + self.TTL
            return dict(status=job["status"], answer=job["answer"], refs=job["refs"],
                        choice=job["plan"].choice)

    def run(self, job, q, guard):
        def cancelled():
            with self.lock:
                return not self._valid(job, guard)

        def emit(piece):
            with self.lock:
                if not self._valid(job, guard):
                    raise InterruptedError
                job["answer"] += piece
                require(len(job["answer"].encode()) <= 65536)

        try:
            if not self.slots.acquire(False):
                raise model.Overloaded()
            try:
                answer, refs = respond("personal", self.root, job["mode"], job["stamp"], q,
                                       [], job["plan"], emit, cancelled)
            finally:
                self.slots.release()
            status = "completed"
        except Exception as exc:
            answer, refs = "", []
            status = ("unavailable" if isinstance(exc, model.Unavailable) else
                      exc.status if isinstance(exc, (conversation.TranslationError, conversation.OutputError)) else
                      "context_limit" if isinstance(exc, model.ContextLimit) else
                      "busy" if isinstance(exc, model.Overloaded) else "failed")
        with self.lock:
            if self._valid(job, guard):
                job.update(answer=answer, refs=refs, status=status, deadline=time.monotonic()+self.TTL)


def review_memory(root, scope, body, sources=None, writable=True, guard=contextlib.nullcontext, history_read=True):
    store = memory.Memory(scope)
    if sources is not None and (scope != "personal" or root == store.root):
        raise PermissionError
    # Hold the history lock through approval so deletion cannot race a stale proposal.
    if history_read and body.get("op") in ("list", "approve", "dismiss", "mute") and (
            root/"Conversations"/(scope+".sqlite")).exists():
        with Store(root, scope).connect() as db:
            return memory.review(store, db, body, sources, writable, guard)
    return memory.review(store, None, body, sources, writable, guard)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        body = json.load(sys.stdin)
        scope = body.pop("scope")
        if body.pop("memory", False):
            reply = review_memory(ROOT, scope, body)
        else:
            reply = Store(ROOT, scope).request(body)
        print(json.dumps(reply, ensure_ascii=False))
    except memory.CapacityError as error:
        print(json.dumps(dict(error=error.reason)))
    except RuntimeError:
        print('{"error":"schema"}')
    except Exception:
        print('{"error":"refresh"}')

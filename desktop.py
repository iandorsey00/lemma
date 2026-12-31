"""One private stdin/stdout session for the macOS client."""

import contextlib
import io
import json
from pathlib import Path
import sys

# Isolated Python mode excludes the script directory. Load only bundled modules.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_intelligence
from identity import ACTIVE_IDENTITY
from conversation import assistant, profile, prompt
from library_search import Index, collect
from memory import Memory, KINDS, category, records


def emit(**event):
    print(json.dumps(event, ensure_ascii=False), flush=True)


class Session:
    def __init__(self):
        self.scope = None
        self.revision = None
        self.histories = {False: [], True: []}
        self.index = None
        self.root = None
        self.notice = ""

    def handle(self, message):
        scope = message["scope"]
        store = Memory(scope)
        if scope != self.scope:
            self.__init__()
            self.scope = scope
        action = message["action"]
        if action == "identity":
            emit(assistant=assistant(scope).name)
            return
        if action in ("add", "correct", "forget"):
            text = message.get("text", "").strip()
            if action == "add":
                kind = message["kind"]
                if kind not in KINDS:
                    raise ValueError("Choose a memory category.")
                store.run(
                    "/remember-docs" if message.get("docs") else "/remember",
                    kind + ": " + text,
                )
            else:
                key = message["key"]
                if not key.isdecimal():
                    raise ValueError("Invalid memory ID.")
                store.run(
                    "/" + action, key + " " + text if action == "correct" else key
                )
        snapshot = store.load()
        if self.revision != snapshot["revision"]:
            self.histories = {False: [], True: []}
            self.revision = snapshot["revision"]
        items = snapshot["items"]
        if action in ("memories", "add", "correct", "forget"):
            emit(
                memories=[
                    dict(id=k, text=v["text"], docs=v["docs"], kind=category(v)[0])
                    for k, v in items.items()
                ]
            )
            return
        if action != "ask":
            raise ValueError("Unknown action.")
        q = message["text"].strip()
        if not q or len(q.encode()) > 1000:
            raise ValueError("Questions must be 1–1,000 UTF-8 bytes.")
        model = message.get("model", local_intelligence.CHAT_MODEL)
        if model not in (local_intelligence.CHAT_MODEL, local_intelligence.MODEL):
            raise ValueError("Choose an installed local model.")
        path = message.get("folder")
        docs = bool(path)
        if docs:
            key = (path, bool(message.get("recursive")), bool(message.get("semantic")))
            if key != self.root:
                with local_intelligence.folder(path) as fd:
                    passages, skipped, _ = collect(fd, key[1])
                if not passages:
                    raise ValueError(
                        "No readable documents found. Check the folder and file types."
                    )
                self.root = key
                self.index = Index(passages, local_intelligence.request if key[2] else None)
                self.notice = (
                    f"Skipped {len(skipped)} unreadable or oversized entries."
                    if skipped
                    else ""
                )
                self.histories[True] = []
        history = self.histories[docs]
        identity = assistant(scope)
        stream = local_intelligence.Stream(lambda piece: emit(delta=piece, assistant=identity.name))
        selected = ACTIVE_IDENTITY.set(identity)
        active = local_intelligence.ACTIVE_MODEL.set(model)
        channel = local_intelligence.ACTIVE_STREAM.set(stream)
        evidence = []
        warning = io.StringIO()
        try:
            if docs:
                with contextlib.redirect_stderr(warning):
                    reply = local_intelligence.answer(
                        self.index,
                        q,
                        history,
                        False,
                        [],
                        records(items.values(), True),
                        evidence,
                    )
            else:
                payload = dict(question=q, history=history)
                if scope == "personal":
                    prefs = profile()
                    if prefs:
                        payload["preferences"] = prefs
                if items:
                    payload["saved_memories"] = records(items.values())
                system = (
                    prompt()
                    + """
The user is in Lemma's native macOS app. Direct them to the Memory editor for saves
and changes. Slash commands are CLI-only. Choose folder enables Documents mode.
You cannot click controls or perform actions yourself."""
                )
                reply = local_intelligence.clean_reply(local_intelligence.chat(system, payload))
        finally:
            ACTIVE_IDENTITY.reset(selected)
            local_intelligence.ACTIVE_STREAM.reset(channel)
            local_intelligence.ACTIVE_MODEL.reset(active)
        self.histories[docs] = (history + [(q[:250], reply[:400])])[-2:]
        emit(
            assistant=identity.name,
            answer=local_intelligence.display(reply),
            sources=evidence,
            notice=" ".join(
                part
                for part in [self.notice if docs else "", warning.getvalue().strip()]
                if part
            ),
        )


if __name__ == "__main__":
    session = Session()
    for line in sys.stdin:
        try:
            session.handle(json.loads(line))
        except ConnectionRefusedError:
            emit(error="Ollama is offline. Start the local service and try again.")
        except Exception as exc:
            emit(error=local_intelligence.display(str(exc)) or "The local request failed.")

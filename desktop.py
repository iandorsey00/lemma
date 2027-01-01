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
from memory import guidance, relevant, Memory, KINDS, category, records


def emit(**event):
    if "error" in event:
        try:
            if assistant("personal").language == "zh-Hans":
                event["error"] = {
                    "Ollama is offline. Start the local service and try again.": "Ollama 未运行。请启动本地服务后重试。",
                    "No readable documents found. Check the folder and file types.": "没有可读取的文档，请检查文件夹和文件类型。",
                    "Questions must be 1–1,000 UTF-8 bytes.": "问题长度需为 1 到 1000 个 UTF-8 字节。",
                    "Memories changed. Reopen Memory to review them.": "记忆已更改，请重新打开记忆并检查内容。",
                    "The local request failed.": "本地请求失败。",
                    "Local model unavailable. Check Ollama or select another mode.": "本地模型不可用。请检查 Ollama 或选择其他模式。",
                    "Output format check failed. Select Quality and retry.": "输出格式检查失败。请选择高质量后重试。",
                    "Translation may omit text. Select Quality and retry.": "译文可能有遗漏。请选择高质量后重试。",
                    "Negation may have changed. Select Quality and retry.": "否定含义可能有误。请选择高质量后重试。",
                    "Protected text or layout changed. Select Quality and retry.": "受保护的文字或格式有变化。请选择高质量后重试。",
                    "Translation could not be verified. Try a shorter source or Quality.": "译文未通过检查。请缩短原文或选择高质量。",
                    "Local model busy. Try again shortly.": "本地模型正忙，请稍后重试。",
                    "Context too large. Shorten the source or start a new chat.": "上下文过长。请缩短原文或新建对话。",
                    "Choose an installed local model.": "请选择已安装的本地模型。"
                }.get(event["error"],event["error"])
        except (ValueError, OSError):
            pass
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
        if action == "deleteMemories":
            if message.get("confirm") != scope:
                raise ValueError("Confirm the selected scope first.")
            store.clear(message.get("revision"))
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
        snapshot = (store.load() if action != "ask" or message.get("personalContext", True)
                    else {"revision": None, "items": {}})
        # Drop cached follow-ups when expiring records leave the active set.
        active_ids = tuple(snapshot["items"])
        if self.revision != snapshot["revision"] or active_ids != getattr(self, "active_ids", ()):
            self.active_ids = active_ids
            self.histories = {False: [], True: []}
            self.revision = snapshot["revision"]
        items = snapshot["items"]
        if action in ("memories", "add", "correct", "forget", "deleteMemories"):
            emit(
                revision=snapshot["revision"],
                memories=[
                    dict(id=k, text=v["text"], docs=v["docs"], kind=category(v)[0], source=v.get("source", "user"))
                    for k, v in items.items()
                ]
            )
            return
        if action != "ask":
            raise ValueError("Unknown action.")
        q = message["text"].strip()
        if not q or len(q.encode()) > 1000:
            raise ValueError("Questions must be 1–1,000 UTF-8 bytes.")
        identity = assistant(scope)
        instruction = guidance(q, identity.language == "zh-Hans", False)
        if instruction:
            emit(assistant=identity.name, answer=instruction, sources=[])
            return
        mode = message.get("model", "quality")
        mode = {local_intelligence.CHAT_MODEL: "quality", local_intelligence.MODEL: "fast"}.get(mode, mode)
        # Older desktop clients keep their existing defaults. The current UI opts in explicitly.
        context = message.get("personalContext", True)
        if context != getattr(self, "context", None):
            self.histories = {False: [], True: []}
            self.context = context
        if not context:
            items = {}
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
        plan = local_intelligence.ModelPlan(mode, q, history, docs)
        stream = local_intelligence.Stream(lambda piece: emit(delta=piece, assistant=identity.name))
        selected = ACTIVE_IDENTITY.set(identity)
        active = local_intelligence.ACTIVE_MODEL.set(plan.name)
        routing = local_intelligence.ACTIVE_PLAN.set(plan)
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
                        records(relevant(items.values(), q) if any("meta" in i for i in items.values()) else items.values(), True),
                        evidence,
                    )
            else:
                payload = dict(question=q, history=history)
                if scope == "personal" and context:
                    prefs = profile()
                    if prefs:
                        payload["preferences"] = prefs
                selected_items = relevant(items.values(), q)
                if selected_items:
                    payload["saved_memories"] = records(selected_items)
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
            local_intelligence.ACTIVE_PLAN.reset(routing)
        self.histories[docs] = (history + [(q[:250], reply)])[-2:]
        emit(
            assistant=identity.name,
            answer=local_intelligence.display(reply),
            choice=plan.choice,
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

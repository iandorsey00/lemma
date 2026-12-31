"""In-process contract for a future authenticated, account-bound chat worker.

No listener, authentication mechanism, document access or command dispatch.
Construct a separate worker under the intended OS account for each session.
"""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ChatEndpoint:
    respond: Callable[[str], str]

    @staticmethod
    def question(request):
        if type(request) is not dict or set(request) != {"action", "text"}:
            raise ValueError("Expected action and text only")
        text = request["text"]
        if (request["action"] != "chat" or type(text) is not str or
                not text.strip() or len(text.encode("utf-8")) > 1000 or
                text.lstrip().startswith("/") or "\x00" in text):
            raise ValueError("Invalid chat request")
        return text

    def handle(self, request):
        return {"answer": self.respond(self.question(request))}


def local_chat(scope):
    """Bind a scope in trusted code. Each call is stateless and excludes user data."""
    import local_intelligence
    import conversation
    from identity import ACTIVE_IDENTITY

    selected = conversation.assistant(scope)

    def respond(text):
        identity = ACTIVE_IDENTITY.set(selected)
        model = local_intelligence.ACTIVE_MODEL.set(local_intelligence.CHAT_MODEL)
        stream = local_intelligence.ACTIVE_STREAM.set(None)
        try:
            system = conversation.prompt() + (
                "\nThis endpoint supports only plain chat. No commands, memory or files."
            )
            return local_intelligence.display(local_intelligence.clean_reply(
                local_intelligence.chat(system, {"question": text, "history": []})
            ))
        finally:
            local_intelligence.ACTIVE_STREAM.reset(stream)
            local_intelligence.ACTIVE_MODEL.reset(model)
            ACTIVE_IDENTITY.reset(identity)

    return ChatEndpoint(respond)

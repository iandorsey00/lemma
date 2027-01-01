"""Copy this driver into each reviewed checkout. Dry by default. No saved data."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import conversation
import history
import local_intelligence as engine
from identity import Identity

# Fixed pairs prevent a different model answer changing the next input.
PAIRS = [["Which sample is blue?", "The blue sample is TILE-17."],
         ["Which sample is green?", "The green sample is TILE-28."]]
QUESTIONS = ["Which sample is blue? Answer in one sentence.",
             "Which sample is green? Answer in one sentence."]


def trial(root, args, pairs, question, prior):
    row = dict(mode=args.mode, history_pairs=len(pairs), live=args.live)
    model = engine.CHAT_MODEL if args.mode == "quality" else engine.MODEL
    if args.live:
        # Observe residency outside the timed interval, even on 7C.
        with contextlib.closing(engine.http.client.HTTPConnection("127.0.0.1", 11434, timeout=3)) as conn:
            conn.request("GET", "/api/ps")
            row["warm"] = any(m.get("name") == model for m in json.load(conn.getresponse())["models"])
    start = time.perf_counter()
    selected = model
    if hasattr(engine, "ModelPlan"):
        selected = engine.ModelPlan(args.mode, question, pairs)
    previous_request, read = engine.request, engine.Stream.read
    prefix = []
    discover = getattr(engine, "inventory", None)
    row["discovery_s"] = 0.0

    def inventory(endpoint, tags):
        started = time.perf_counter()
        result = discover(endpoint, tags)
        row["discovery_s"] += time.perf_counter()-started
        return result

    def emit(_):
        row.setdefault("first_s", time.perf_counter()-start)

    def capture(stream, response):
        def events():
            for line in response:
                if line.strip():
                    data = json.loads(line)
                    if data.get("done"):
                        for key in ("load_duration", "prompt_eval_duration", "prompt_eval_count",
                                    "eval_duration", "eval_count", "total_duration"):
                            if type(data.get(key)) is int:
                                row[key] = data[key]
                yield line
        return read(stream, events())

    def request(endpoint, body):
        if endpoint != "chat" or body["model"] != model:
            raise ValueError("Unexpected request")
        prompt = "\n".join(m["content"] for m in body["messages"]).encode()
        prefix.append(prompt)
        row.update(preparation_s=time.perf_counter()-start-row["discovery_s"],
                   prompt_bytes=len(prompt), common_bytes=len(os.path.commonprefix([prior, prompt])),
                   context=body["options"]["num_ctx"])
        # Hold allocation and residency constant across implementations by default.
        if not args.defaults:
            body["options"]["num_ctx"] = 8192
            body["keep_alive"] = "90s"
        row["effective_context"] = body["options"]["num_ctx"]
        if args.live:
            return previous_request(endpoint, body)
        return dict(message=dict(content="Synthetic reply."))

    with patch.object(engine, "request", request), patch.object(engine.Stream, "read", capture), \
            patch.object(engine, "inventory", inventory, create=True):
        history.respond("personal", root, "", "", question, pairs, selected, emit, lambda: False)
    if args.live:
        row["elapsed_s"] = time.perf_counter()-start
    else:
        del row["preparation_s"], row["discovery_s"]
    return row, prefix[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("quality", "fast"), default="quality")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--defaults", action="store_true")
    parser.add_argument("--pause", type=float, default=4)
    parser.add_argument("--rounds", type=int, choices=range(1, 11), default=2)
    args = parser.parse_args()
    previous = b""
    with tempfile.TemporaryDirectory() as home, patch.object(conversation, "PROFILE", Path(home)/"unused"), \
            patch.object(conversation, "assistant", return_value=Identity(language="en")):
        if not args.live:
            engine.inventory = lambda *_: {engine.MODEL, engine.CHAT_MODEL}
        elif not hasattr(engine, "inventory"):
            # 7C predates model discovery. Check built-in local assignments before use.
            with contextlib.closing(engine.http.client.HTTPConnection("127.0.0.1", 11434, timeout=3)) as conn:
                conn.request("GET", "/api/tags")
                tags = json.load(conn.getresponse())["models"]
                name = engine.CHAT_MODEL if args.mode == "quality" else engine.MODEL
                if not any(t.get("name") == name and not t.get("remote_host") and not t.get("remote_model")
                           for t in tags):
                    parser.error("Missing local model")
        for cycle in range(args.rounds):
            for pairs in ([], PAIRS):
                for index, question in enumerate(QUESTIONS):
                    if args.live and previous:
                        time.sleep(args.pause)
                    row, previous = trial(Path(home), args, pairs, question, previous)
                    print(json.dumps(dict(row, cycle=cycle, question_index=index)), flush=True)


if __name__ == "__main__":
    main()

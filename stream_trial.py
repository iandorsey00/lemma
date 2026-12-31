"""Measure visible output for two 27B chat turns with synthetic data."""

import json
import sys
from pathlib import Path
import local_intelligence
from benchmark import cases


def trial():
    token = local_intelligence.ACTIVE_MODEL.set("qwen3.5:27b")
    try:
        for name, payload, _, _ in cases():
            if name not in ("projects", "roadmap"):
                continue
            print("Trial ·", name, "· fictional preferences", flush=True)
            with local_intelligence.streaming_turn(timings=True) as stream:
                local_intelligence.chat(local_intelligence.prompt(research="evidence" in payload), payload)
            yield dict(case=name, model=local_intelligence.ACTIVE_MODEL.get(), **stream.timing())
    finally:
        local_intelligence.ACTIVE_MODEL.reset(token)


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x") as report:
        for row in trial():
            print(json.dumps(row), file=report, flush=True)

"""Tracing for the agents (Weeks 8-9).

Always writes a local JSONL trace to traces/<trace_id>.jsonl so learners can debug
without an account. If LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set (and
LANGFUSE_HOST, e.g. https://cloud.langfuse.com), the same spans also go to Langfuse.
"""
import contextlib
import json
import os
import time
import uuid
from pathlib import Path

TRACE_DIR = Path(os.getenv("TRACE_DIR", "traces"))


def _langfuse():
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        return None
    try:
        from langfuse import get_client
        return get_client()
    except Exception:
        return None


class Trace:
    def __init__(self, name: str, input=None, metadata=None):
        self.id = f"{name}_{uuid.uuid4().hex[:8]}"
        self.name = name
        TRACE_DIR.mkdir(exist_ok=True)
        self.path = TRACE_DIR / f"{self.id}.jsonl"
        self.lf = _langfuse()
        self._root = None
        self._root_cm = None
        self.write("trace_start", name=name, input=input, metadata=metadata)
        if self.lf:
            self._root_cm = self.lf.start_as_current_observation(name=name, as_type="agent", input=input,
                                                                  metadata=metadata)
            self._root = self._root_cm.__enter__()

    def write(self, kind, **data):
        with open(self.path, "a") as f:
            f.write(json.dumps({"ts": time.time(), "kind": kind, **data}, default=str) + "\n")

    @contextlib.contextmanager
    def span(self, name: str, as_type: str = "tool", input=None):
        t0 = time.time()
        holder = {"output": None}
        cm = self.lf.start_as_current_observation(name=name, as_type=as_type, input=input) if self.lf else None
        obs = cm.__enter__() if cm else None
        try:
            yield holder
        finally:
            self.write("span", name=name, type=as_type, input=input, output=holder["output"],
                       ms=int((time.time() - t0) * 1000))
            if obs:
                obs.update(output=holder["output"])
                cm.__exit__(None, None, None)

    def end(self, output=None, **metadata):
        self.write("trace_end", output=output, metadata=metadata)
        if self._root:
            self._root.update(output=output, metadata=metadata)
            self._root_cm.__exit__(None, None, None)
            self.lf.flush()

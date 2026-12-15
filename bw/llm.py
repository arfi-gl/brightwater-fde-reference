"""One door to Claude for the whole reference build.

Every call is logged to `llm_calls` (tokens, latency, cost), which is what Week 3's cost
model reads. In offline mode (no API key, or CI) a caller-supplied stand-in produces the
output, and the log row is marked mode='offline' with estimated tokens, so nobody mistakes
it for a real model response.
"""
import time
import uuid
from typing import Callable, TypeVar

from pydantic import BaseModel

from bw import config, db

T = TypeVar("T", bound=BaseModel)


class SpendCapExceeded(RuntimeError):
    pass


def _client():
    import anthropic

    return anthropic.Anthropic(base_url=config.ANTHROPIC_API_BASE)


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = config.PRICES.get(model, config.PRICES["claude-sonnet-5-5"])
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


def spent_so_far() -> float:
    row = db.one("select coalesce(sum(cost_usd),0) as s from llm_calls where mode='live'")
    return float(row["s"]) if row else 0.0


def _log(component, model, mode, tin, tout, ms, run_id, ok=True, error=None):
    db.execute(
        """insert into llm_calls (id, component, model, mode, input_tokens, output_tokens,
               latency_ms, cost_usd, run_id, ok, error)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (str(uuid.uuid4()), component, model, mode, tin, tout, ms,
         cost_usd(model, tin, tout) if mode == "live" else 0, run_id, ok, error),
    )


def _estimate_tokens(text) -> int:
    return max(1, len(text if isinstance(text, str) else str(text)) // 4)


def _content(prompt):
    """A prompt is plain text, or a list of content blocks (e.g. an image block plus text)."""
    return prompt if isinstance(prompt, list) else [{"type": "text", "text": prompt}]


def create(component: str, *, run_id: str | None = None, **kwargs):
    """A raw Messages API call (live mode only), logged and spend-capped like the others.
    Used where the caller runs its own loop, e.g. the Week 6 drill-down node's tool calls."""
    if config.LLM_MODE != "live":
        raise RuntimeError("llm.create needs live mode; callers provide their own offline path")
    if spent_so_far() > config.SPEND_CAP_USD:
        raise SpendCapExceeded(f"Spend cap ${config.SPEND_CAP_USD} reached")
    kwargs.setdefault("model", config.CLAUDE_MODEL)
    t0 = time.time()
    resp = _client().messages.create(**kwargs)
    _log(component, kwargs["model"], "live", resp.usage.input_tokens, resp.usage.output_tokens,
         int((time.time() - t0) * 1000), run_id, ok=resp.stop_reason != "refusal")
    return resp


def complete(component: str, system: str, prompt: str, *, offline: Callable[[], str],
             model: str | None = None, max_tokens: int = 2000, effort: str = "low",
             run_id: str | None = None) -> str:
    """Plain text completion."""
    model = model or config.CLAUDE_MODEL
    t0 = time.time()
    if config.LLM_MODE != "live":
        text = "[OFFLINE STAND-IN] " + offline()
        _log(component, model, "offline", _estimate_tokens(system + prompt), _estimate_tokens(text),
             int((time.time() - t0) * 1000), run_id)
        return text
    if spent_so_far() > config.SPEND_CAP_USD:
        raise SpendCapExceeded(f"Spend cap ${config.SPEND_CAP_USD} reached")
    resp = _client().messages.create(
        model=model, max_tokens=max_tokens, system=system,
        output_config={"effort": effort},
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    _log(component, model, "live", resp.usage.input_tokens, resp.usage.output_tokens,
         int((time.time() - t0) * 1000), run_id, ok=resp.stop_reason != "refusal")
    return text


def parse(component: str, system: str, prompt, schema: type[T], *, offline: Callable[[], T],
          model: str | None = None, max_tokens: int = 2000, effort: str = "low",
          run_id: str | None = None) -> T:
    """Structured output validated against a Pydantic schema."""
    model = model or config.CLAUDE_MODEL
    t0 = time.time()
    if config.LLM_MODE != "live":
        obj = offline()
        _log(component, model, "offline", _estimate_tokens(system) + _estimate_tokens(prompt),
             _estimate_tokens(obj.model_dump_json()), int((time.time() - t0) * 1000), run_id)
        return obj
    if spent_so_far() > config.SPEND_CAP_USD:
        raise SpendCapExceeded(f"Spend cap ${config.SPEND_CAP_USD} reached")
    resp = _client().messages.parse(
        model=model, max_tokens=max_tokens, system=system,
        output_config={"effort": effort}, output_format=schema,
        messages=[{"role": "user", "content": _content(prompt)}],
    )
    _log(component, model, "live", resp.usage.input_tokens, resp.usage.output_tokens,
         int((time.time() - t0) * 1000), run_id, ok=resp.stop_reason != "refusal")
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise ValueError(f"No valid structured output (stop_reason={resp.stop_reason})")
    return resp.parsed_output

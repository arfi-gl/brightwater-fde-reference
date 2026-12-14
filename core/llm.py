"""The one door to Claude. Every call is logged (tokens, cost) for the Week 3 cost model.

No ANTHROPIC_API_KEY? The app runs in offline mode: a fixed stand-in text, labelled as such,
so you can click through everything without an API key or any spend.
"""
import os
import time
from typing import Callable, TypeVar

from pydantic import BaseModel

from core import db

MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")          # small and cheap by default
MODEL_LARGE = os.getenv("CLAUDE_MODEL_LARGE", "claude-sonnet-5-5")  # for the Week 8 agent
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00), "claude-opus-5-5": (4.00, 20.00)}
SPEND_CAP_USD = float(os.getenv("SPEND_CAP_USD", "2"))
T = TypeVar("T", bound=BaseModel)


def live() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and os.getenv("LLM_MODE") != "offline"


def client():
    import anthropic
    # Some dev tools set ANTHROPIC_BASE_URL for themselves; the app always talks to the public API.
    return anthropic.Anthropic(base_url=os.getenv("BW_ANTHROPIC_BASE_URL", "https://api.anthropic.com"))


def cost(model: str, tin: int, tout: int) -> float:
    pin, pout = PRICES.get(model, PRICES["claude-sonnet-5-5"])
    return (tin * pin + tout * pout) / 1e6


def log(component, model, mode, tin, tout, ms):
    db.run("insert into llm_calls (component, model, mode, input_tokens, output_tokens, latency_ms, cost_usd) "
           "values (?,?,?,?,?,?,?)", (component, model, mode, tin, tout, ms,
                                      cost(model, tin, tout) if mode == "live" else 0))


def check_cap():
    spent = db.one("select coalesce(sum(cost_usd),0) s from llm_calls where mode='live'")["s"]
    if spent > SPEND_CAP_USD:
        raise RuntimeError(f"Spend cap of ${SPEND_CAP_USD} reached (set SPEND_CAP_USD to raise it)")


def text(component: str, system: str, prompt: str, offline: Callable[[], str], max_tokens=1000) -> str:
    t0 = time.time()
    if not live():
        out = "[OFFLINE STAND-IN] " + offline()
        log(component, MODEL, "offline", len(system + prompt) // 4, len(out) // 4, 0)
        return out
    check_cap()
    r = client().messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                 output_config={"effort": "low"},
                                 messages=[{"role": "user", "content": prompt}])
    log(component, MODEL, "live", r.usage.input_tokens, r.usage.output_tokens, int((time.time() - t0) * 1000))
    return "".join(b.text for b in r.content if b.type == "text")


def structured(component: str, system: str, prompt: str, schema: type[T], offline: Callable[[], T],
               max_tokens=1500) -> T:
    t0 = time.time()
    if not live():
        out = offline()
        log(component, MODEL, "offline", len(system + prompt) // 4, len(out.model_dump_json()) // 4, 0)
        return out
    check_cap()
    r = client().messages.parse(model=MODEL, max_tokens=max_tokens, system=system,
                                output_config={"effort": "low"}, output_format=schema,
                                messages=[{"role": "user", "content": prompt}])
    log(component, MODEL, "live", r.usage.input_tokens, r.usage.output_tokens, int((time.time() - t0) * 1000))
    if r.parsed_output is None:
        raise ValueError(f"Claude returned no valid output (stop_reason={r.stop_reason})")
    return r.parsed_output

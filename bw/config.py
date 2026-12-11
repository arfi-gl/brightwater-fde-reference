"""Shared settings, read from environment variables (see .env.example)."""
import os
from datetime import date

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/brightwater")

# Claude. Default to the small model; use the larger one only where a task needs it.
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")
CLAUDE_MODEL_LARGE = os.getenv("CLAUDE_MODEL_LARGE", "claude-sonnet-5-5")
# The Anthropic SDK honours ANTHROPIC_BASE_URL. Some dev environments set it for other
# tools, so the app uses its own variable and defaults to the public API.
ANTHROPIC_API_BASE = os.getenv("BW_ANTHROPIC_BASE_URL", "https://api.anthropic.com")

# live  = call Claude (needs ANTHROPIC_API_KEY)
# offline = deterministic stand-in text, clearly labelled, used by CI and when no key is set
LLM_MODE = os.getenv("LLM_MODE") or ("live" if os.getenv("ANTHROPIC_API_KEY") else "offline")

# Per-learner spend guard for the whole app (USD). Calls stop once logged spend passes it.
SPEND_CAP_USD = float(os.getenv("SPEND_CAP_USD", "5"))

# The synthetic world runs to the end of November 2026. Everything computes "today" from here
# so results are reproducible whatever day the demo runs.
AS_OF = date.fromisoformat(os.getenv("BW_AS_OF", "2026-11-30"))

# USD per million tokens (input, output). Checked Dec 2026; update if prices change.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

"""Runtime configuration, read once per task from the environment.

The evaluator injects MODEL_NAME, MODEL_BASE_URL / OPENAI_BASE_URL and
MODEL_API_KEY / OPENAI_API_KEY for every model, so the same code runs on any
OpenAI-compatible endpoint: the Google-sponsored gateway (Gemini 4 Neon,
Hydrogen, Carbon, Argon, Gemini 3.8 Flash, Claude Opus 5.5, open-weight
models) or a local llama-server / vLLM.

Local development override: set PLE_LOCAL_MODEL_URL (e.g.
http://127.0.0.1:8095/v1) and optionally PLE_LOCAL_MODEL_NAME and
PLE_LOCAL_MODEL_KEY. When set, it wins over the injected endpoint.
"""

from __future__ import annotations

import dataclasses
import os


def _int(name: str, default: int) -> int:
  try:
    return int(os.environ.get(name, "") or default)
  except ValueError:
    return default


def _float(name: str, default: float) -> float:
  try:
    return float(os.environ.get(name, "") or default)
  except ValueError:
    return default


@dataclasses.dataclass
class Config:
  model: str
  base_url: str
  api_key: str
  local: bool
  max_output_tokens: int
  context_tokens: int
  compact_at_tokens: int
  max_total_tokens: int
  request_timeout_sec: float
  reasoning_effort: str
  tool_mode: str  # auto | native | text
  max_fix_rounds: int
  result_chars: int
  mcp_schema_budget_chars: int
  reserve_sec: float

  @property
  def is_claude(self) -> bool:
    return "claude" in self.model.lower()

  @property
  def is_gemini(self) -> bool:
    return "gemini" in self.model.lower()


def load() -> Config:
  local_url = os.environ.get("PLE_LOCAL_MODEL_URL", "").strip()
  local = bool(local_url)
  if local:
    base_url = local_url
    model = os.environ.get("PLE_LOCAL_MODEL_NAME") or "local-model"
    api_key = os.environ.get("PLE_LOCAL_MODEL_KEY") or "local"
  else:
    base_url = (
        os.environ.get("MODEL_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or ""
    )
    model = os.environ.get("MODEL_NAME") or "unknown-model"
    api_key = (
        os.environ.get("MODEL_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or "none"
    )
  # Small local models usually have a smaller window than the sponsored ones.
  default_ctx = 16384 if local else 200000
  context = _int("PLE_CONTEXT_TOKENS", default_ctx)
  compact = _int("PLE_COMPACT_AT_TOKENS", int(context * 0.7))
  return Config(
      model=model,
      base_url=base_url.rstrip("/"),
      api_key=api_key,
      local=local,
      max_output_tokens=_int(
          "PLE_MAX_OUTPUT_TOKENS", 4096 if local else 32000
      ),
      context_tokens=context,
      compact_at_tokens=compact,
      # Hard guard: stop calling the model well before 100M tokens per task.
      max_total_tokens=_int("PLE_MAX_TOTAL_TOKENS", 90_000_000),
      request_timeout_sec=_float("PLE_REQUEST_TIMEOUT_SEC", 1800.0),
      reasoning_effort=os.environ.get("PLE_REASONING_EFFORT", "").strip(),
      tool_mode=os.environ.get("PLE_TOOL_MODE", "auto").strip().lower(),
      max_fix_rounds=_int("PLE_MAX_FIX_ROUNDS", 2),
      result_chars=_int("PLE_RESULT_CHARS", 6000 if local else 20000),
      mcp_schema_budget_chars=_int(
          "PLE_MCP_SCHEMA_BUDGET_CHARS", 12000 if local else 60000
      ),
      reserve_sec=_float("PLE_RESERVE_SEC", 60.0),
  )


# USD per 1M tokens: (input, output, cached input). Source: Kaggle discussion
# "Model Pricing Clarification" for this competition. Unknown models cost 0.
PRICES: dict[str, tuple[float, float, float]] = {
    "gemini-4-carbon": (4.00, 20.00, 0.20),
    "gemini-4-neon": (3.00, 15.00, 0.15),
    "gemini-4-hydrogen": (1.50, 7.50, 0.075),
    "gemini-4-argon": (4.00, 20.00, 0.20),
    "gemini-3.8-flash": (1.50, 7.50, 0.15),
    "gemini-3.1-pro-preview": (2.00, 12.00, 0.20),
    "gemma-4-26b": (0.15, 0.60, 0.015),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "gpt-oss-120b": (0.09, 0.36, 0.09),
    "glm-5.2": (1.40, 4.40, 0.14),
    "llama-4-maverick": (0.35, 1.15, 0.35),
}


def price_for(model: str) -> tuple[float, float, float] | None:
  name = model.lower().split("/")[-1]
  for key, price in PRICES.items():
    if key in name:
      return price
  return None


"""OpenAI-compatible chat client using only the standard library.

Works against the competition model gateway, any OpenAI-compatible provider,
or a local llama-server. Streams responses so long reasoning turns keep the
egress connection active, retries 429/5xx/dropped streams with backoff, never
retries a 400 unchanged, and falls back from native tool calling to a plain
text tool protocol when an endpoint rejects the tools field.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

from ple_config import Config

RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524}
BACKOFF = (2, 5, 15, 30, 60, 60)
CONTEXT_FULL = re.compile(
    r"context.?(length|window|size)|prompt is too long|maximum prompt length"
    r"|exceed[^.]{0,40}(token|context)|too many tokens|n_ctx",
    re.I,
)


class ModelError(Exception):
  def __init__(self, message: str, status: int | None = None, body: str = ""):
    super().__init__(message)
    self.status = status
    self.body = body


class ContextFull(ModelError):
  pass


class ToolsUnsupported(ModelError):
  pass


def _post_stream(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float):
  data = json.dumps(payload).encode()
  req = urllib.request.Request(url, data=data, headers=headers, method="POST")
  return urllib.request.urlopen(req, timeout=timeout)


def _read_response(resp) -> dict[str, Any]:
  """Reads a streamed or plain JSON chat completion into one message."""
  ctype = (resp.headers.get("Content-Type") or "").lower()
  if "text/event-stream" not in ctype:
    return json.loads(resp.read().decode("utf-8", "replace"))
  content: list[str] = []
  reasoning: list[str] = []
  calls: dict[int, dict[str, Any]] = {}
  usage: dict[str, Any] = {}
  finish = None
  saw_done = False
  for raw in resp:
    line = raw.decode("utf-8", "replace").strip()
    if not line.startswith("data:"):
      continue
    data = line[5:].strip()
    if data == "[DONE]":
      saw_done = True
      break
    try:
      chunk = json.loads(data)
    except ValueError:
      continue
    if isinstance(chunk.get("error"), (dict, str)):
      raise ModelError(f"stream error: {str(chunk['error'])[:500]}")
    if chunk.get("usage"):
      usage = chunk["usage"]
    for choice in chunk.get("choices") or []:
      delta = choice.get("delta") or choice.get("message") or {}
      if isinstance(delta.get("content"), str):
        content.append(delta["content"])
      for key in ("reasoning_content", "reasoning"):
        if isinstance(delta.get(key), str):
          reasoning.append(delta[key])
      for tc in delta.get("tool_calls") or []:
        idx = tc.get("index", 0) or 0
        slot = calls.setdefault(
            idx, {"id": tc.get("id") or f"call_{idx}", "type": "function",
                  "function": {"name": "", "arguments": ""}}
        )
        if tc.get("id"):
          slot["id"] = tc["id"]
        # Gemini 3 requires the thought signature to be echoed on the next turn.
        if tc.get("extra_content") is not None:
          slot["extra_content"] = tc["extra_content"]
        fn = tc.get("function") or {}
        if fn.get("name"):
          slot["function"]["name"] += fn["name"] if not slot["function"]["name"] else ""
          if not slot["function"]["name"]:
            slot["function"]["name"] = fn["name"]
        if isinstance(fn.get("arguments"), str):
          slot["function"]["arguments"] += fn["arguments"]
        elif isinstance(fn.get("arguments"), dict):
          slot["function"]["arguments"] = json.dumps(fn["arguments"])
      if choice.get("finish_reason"):
        finish = choice["finish_reason"]
  if finish is None and not saw_done:
    raise ModelError("stream ended without a finish reason")
  message: dict[str, Any] = {"role": "assistant", "content": "".join(content)}
  if calls:
    message["tool_calls"] = [calls[i] for i in sorted(calls)]
  return {"choices": [{"message": message, "finish_reason": finish}], "usage": usage}


class ModelClient:
  def __init__(self, config: Config, log=None):
    self.config = config
    self.log = log
    self.native_tools = config.tool_mode != "text"
    self.calls = 0
    self.input_tokens = 0
    self.output_tokens = 0
    self.cached_tokens = 0
    self.last_prompt_tokens = 0
    self.seconds = 0.0
    self.send_reasoning = bool(config.reasoning_effort)
    self.stream = True

  @property
  def total_tokens(self) -> int:
    return self.input_tokens + self.output_tokens

  def _headers(self) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {self.config.api_key}",
        "Accept": "text/event-stream, application/json",
        "User-Agent": "ple-plan-verify-tracker/0.1",
    }

  def _mark_cache(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Claude caches only marked prefixes: mark system prompt and newest message."""
    if not self.config.is_claude:
      return messages
    out = [dict(m) for m in messages]
    for i in {0, len(out) - 1}:
      c = out[i].get("content")
      if isinstance(c, str) and c:
        out[i]["content"] = [{
            "type": "text",
            "text": c,
            "cache_control": {"type": "ephemeral"},
        }]
    return out

  def _payload(self, messages, tools, max_tokens) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": self.config.model,
        "messages": self._mark_cache(messages),
        "max_tokens": max_tokens or self.config.max_output_tokens,
        "stream": self.stream,
    }
    if self.stream:
      payload["stream_options"] = {"include_usage": True}
    if tools and self.native_tools:
      payload["tools"] = tools
      payload["tool_choice"] = "auto"
    if self.send_reasoning and self.config.reasoning_effort:
      payload["reasoning_effort"] = self.config.reasoning_effort
    return payload

  async def chat(
      self,
      messages: list[dict[str, Any]],
      tools: list[dict[str, Any]] | None = None,
      max_tokens: int | None = None,
      deadline_left=None,
  ) -> dict[str, Any]:
    """Returns {"message": ..., "finish_reason": ..., "usage": {...}}."""
    url = self.config.base_url + "/chat/completions"
    attempt = 0
    started = time.monotonic()
    while True:
      payload = self._payload(messages, tools, max_tokens)
      try:
        result = await asyncio.to_thread(self._once, url, payload)
        self.seconds += time.monotonic() - started
        return self._account(result)
      except urllib.error.HTTPError as exc:
        body = ""
        try:
          body = exc.read().decode("utf-8", "replace")
        except Exception:
          pass
        status = exc.code
        if status == 400 and CONTEXT_FULL.search(body):
          raise ContextFull("context window full", status, body) from None
        if status == 400 and tools and self.native_tools and re.search(
            r"tool", body, re.I
        ):
          self.native_tools = False
          continue
        if status == 400 and self.send_reasoning and "reasoning" in body.lower():
          self.send_reasoning = False
          continue
        if status == 400 and self.stream and "stream" in body.lower():
          self.stream = False
          continue
        if status in RETRY_STATUS and attempt < len(BACKOFF):
          await self._wait(attempt, deadline_left)
          attempt += 1
          continue
        raise ModelError(f"HTTP {status}: {body[:800]}", status, body) from None
      except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ModelError, ValueError) as exc:
        if attempt < len(BACKOFF):
          if self.log:
            await self.log(f"model: retry after {type(exc).__name__}: {str(exc)[:200]}")
          await self._wait(attempt, deadline_left)
          attempt += 1
          continue
        raise ModelError(f"model call failed: {type(exc).__name__}: {exc}") from None

  async def _wait(self, attempt: int, deadline_left) -> None:
    wait = BACKOFF[min(attempt, len(BACKOFF) - 1)]
    if deadline_left is not None:
      left = deadline_left()
      if left is not None:
        wait = max(0.0, min(wait, left - 5))
    await asyncio.sleep(wait)

  def _once(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
    resp = _post_stream(
        url, self._headers(), payload, self.config.request_timeout_sec
    )
    with resp:
      return _read_response(resp)

  def _account(self, result: dict[str, Any]) -> dict[str, Any]:
    self.calls += 1
    usage = result.get("usage") or {}
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    details = usage.get("prompt_tokens_details") or {}
    cached = int(
        details.get("cached_tokens")
        or usage.get("cache_read_input_tokens")
        or 0
    )
    self.input_tokens += prompt
    self.output_tokens += completion
    self.cached_tokens += cached
    self.last_prompt_tokens = prompt
    choice = (result.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    return {
        "message": message,
        "finish_reason": choice.get("finish_reason"),
        "usage": {
            "input_tokens": prompt,
            "output_tokens": completion,
            "cache_read_tokens": cached,
        },
    }

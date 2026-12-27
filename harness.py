
"""Plan -> work -> fresh-context verify harness for PLE.

Flow for each task:
1. Intake: parse deliverable paths from the instruction, inventory the
   workspace, connect to and filter the task's MCP servers, and write small
   placeholders for missing text deliverables so a timeout never leaves the
   expected path absent.
2. Plan: a read-only planner inspects the files and writes a checklist of
   deliverables, paths, formats, method and checks.
3. Work: the worker executes the plan with container tools, MCP tools and
   deterministic checks, and writes the deliverables.
4. Verify: deterministic checks, then a fresh-context verifier that sees only
   the task, the plan and the worker summary. Gaps go back to the worker for
   up to two repair rounds.
5. Finish: always return a summary, which taskbridge sends as done. The
   summary is kept up to date in session.final_message so a cancel/timeout
   still reports what was delivered.

Budgets: time shares per phase, a reserve before the deadline, context
compaction when the prompt approaches the window, and a hard token guard.
"""

from __future__ import annotations

import asyncio
import json
import posixpath
import re
import time
from typing import Any

import taskbridge
import ple_config
import ple_intake
from ple_mcp import ToolCatalog
from ple_model import ContextFull, ModelClient, ModelError
from ple_tools import (
    READ_ONLY_TOOLS,
    WORKER_TOOLS,
    ToolBox,
    deterministic_checks,
    normalize_native_calls,
    parse_text_calls,
    text_protocol_help,
)

FENCE = re.compile(r"<fence>(?:bash|sh|shell)?[ \t]*\n(.*?)<fence>", re.S)
LITERAL = re.compile(
    r"(?:entire|whole|full) content (?:is|should be|must be)(?: the single line| exactly)?:?\s*\n+([^\n]+)",
    re.I,
)


def bash_fences(text: str) -> list[str]:
  parts = (text or "").split(chr(96) * 3)
  out = []
  for i in range(1, len(parts) - 1, 2):
    block = parts[i]
    head, _, body = block.partition("\n")
    lang = head.strip().lower()
    if lang in ("", "bash", "sh", "shell") and body.strip():
      out.append(body.strip())
  return out


def literal_content(instruction: str) -> str | None:
  m = LITERAL.search(instruction)
  if not m:
    return None
  value = m.group(1).strip()
  if value.startswith(chr(96)) and value.endswith(chr(96)) and len(value) > 1:
    value = value[1:-1]
  return value if 0 < len(value) <= 200 else None


PLAN_SHARE = 0.12  # planner may use time until this share of the task is gone
WORK_UNTIL_LEFT = 0.30  # worker wraps up when this share of time is left
VERIFY_UNTIL_LEFT = 0.12
MAX_TURNS = {"plan": 14, "work": 80, "verify": 14, "repair": 30}
MAX_NUDGES = 3

PLANNER = """You are the planning engineer for a task in a Linux container with no internet access. Bash starts in {workdir}.
Inspect the instruction and the task files with read-only tools. Do not create, modify or delete any file.
Then reply, without calling a tool, with a concise plan:
1. Deliverables: every output file with its exact path and format, and what it must contain.
2. Inputs: which files hold the data, and what to extract from them.
3. Method: the engineering steps, codes/standards, units and calculations, done with code rather than by hand.
4. Checks: deterministic checks that prove each deliverable is correct and complete.
Respect any instruction such as "do not create any other files"."""

WORKER = """You are an expert professional engineer solving a task in a Linux container with no internet access. Your tools act inside it; bash starts in {workdir}.
Rules:
- Read the whole instruction and the files it points to before writing.
- Put every deliverable exactly at the path, name and format the instruction asks for. If a format is open, prefer .md, .txt, .csv, .json, .docx, .xlsx or .pdf.
- Compute with code, keep units consistent, and show key numbers.
- Follow constraints such as "do not create any other files".
- Use check_deliverables and reopen what you wrote before finishing.
- A placeholder file may already exist at a deliverable path; replace it with the real content.
When done, reply without calling a tool: a short summary of each deliverable, its path, and the key results."""

VERIFIER = """You are an independent reviewer checking an engineer's deliverables in a Linux container. Bash starts in {workdir}. Do not create, modify or delete any file.
Open every deliverable the task asks for and check it against the task: exact path and name, format, every required section or field, and the key numbers, recomputed where feasible.
If everything the task requires is present and correct, reply with the single word PASS and nothing else.
Otherwise reply with a numbered list of concrete gaps, each specific enough to fix. Do not list optional improvements."""


class Budget:
  def __init__(self, session: Any, config: ple_config.Config, client: ModelClient):
    self.session = session
    self.config = config
    self.client = client
    self.total = session.limits.get("agent_timeout_sec")
    self.started = time.monotonic()

  def left(self) -> float | None:
    return self.session.time_left()

  def reserve(self) -> float:
    if not isinstance(self.total, (int, float)) or self.total <= 0:
      return self.config.reserve_sec
    return max(8.0, min(self.config.reserve_sec, self.total * 0.1))

  def phase_stop_left(self, left_share: float) -> float:
    """Seconds-left threshold at which a phase must wrap up."""
    if not isinstance(self.total, (int, float)) or self.total <= 0:
      return 0.0
    return max(self.reserve() + 5, self.total * left_share)

  def phase_deadline_elapsed(self, share: float) -> float | None:
    """For the planner: stop once this share of the total time has elapsed."""
    if not isinstance(self.total, (int, float)) or self.total <= 0:
      return None
    return self.started + max(20.0, self.total * share)

  def tokens_exhausted(self) -> bool:
    return self.client.total_tokens >= self.config.max_total_tokens

  def cost(self) -> float | None:
    price = ple_config.price_for(self.config.model)
    if price is None:
      return 0.0 if self.config.local else None
    pin, pout, pcache = price
    uncached = max(0, self.client.input_tokens - self.client.cached_tokens)
    return (
        uncached * pin + self.client.cached_tokens * pcache + self.client.output_tokens * pout
    ) / 1e6


def estimate_tokens(messages: list[dict[str, Any]]) -> int:
  return len(json.dumps(messages)) // 3


def compact(messages: list[dict[str, Any]], keep_recent: int = 6, clip_to: int = 600) -> list[dict[str, Any]]:
  """Shrinks old tool results and drops old middle turns, keeping the task."""
  out = [dict(m) for m in messages]
  tail_start = max(2, len(out) - keep_recent)
  for i in range(2, tail_start):
    m = out[i]
    c = m.get("content")
    if isinstance(c, str) and len(c) > clip_to and m.get("role") in ("tool", "user"):
      m["content"] = c[: clip_to // 2] + "\n[... compacted ...]\n" + c[-clip_to // 4 :]
    if m.get("role") == "assistant" and m.get("tool_calls"):
      for tc in m["tool_calls"]:
        a = tc.get("function", {}).get("arguments")
        if isinstance(a, str) and len(a) > 2000:
          tc["function"]["arguments"] = a[:2000]
  # If still huge, drop oldest middle turns but never orphan tool replies.
  while estimate_tokens(out) > 0 and len(out) > keep_recent + 3 and _too_big(out):
    del out[2]
    while len(out) > 3 and out[2].get("role") == "tool":
      del out[2]
  return out


def _too_big(messages: list[dict[str, Any]]) -> bool:
  return False  # size-based dropping is decided by the caller via compact_to


def compact_to(messages: list[dict[str, Any]], target_tokens: int) -> list[dict[str, Any]]:
  out = compact(messages)
  keep_recent = 6
  while estimate_tokens(out) > target_tokens and len(out) > 4:
    # drop the oldest turn after the task message
    idx = 2
    if idx >= len(out) - 2:
      break
    del out[idx]
    while idx < len(out) - 2 and out[idx].get("role") == "tool":
      del out[idx]
    keep_recent -= 1
  if estimate_tokens(out) > target_tokens:
    for m in out[2:]:
      c = m.get("content")
      if isinstance(c, str) and len(c) > 1500:
        m["content"] = c[:1000] + "\n[... compacted ...]"
  return out


class Runner:
  def __init__(self, session: Any):
    self.session = session
    self.config = ple_config.load()
    self.client = ModelClient(self.config, log=session.log)
    self.budget = Budget(session, self.config, self.client)
    self.deliverables: list[ple_intake.Deliverable] = []
    self.catalog: ToolCatalog | None = None
    self.toolbox: ToolBox | None = None
    self.summary = ""
    self.plan = ""
    self.notes: list[str] = []
    self.verdicts: list[str] = []
    self.replies: list[str] = []
    self.commands: set[str] = set()
    self.recoveries = 0

  async def log(self, text: str) -> None:
    await self.session.log(text[:4000])

  # -- model/tool loop -------------------------------------------------------

  async def agent(
      self,
      role: str,
      system: str,
      user: str,
      tools: list[dict[str, Any]],
      read_only: bool,
      stop_when,
      max_turns: int,
      history: list[dict[str, Any]] | None = None,
  ) -> tuple[str, list[dict[str, Any]]]:
    text_mode = not self.client.native_tools
    sys_text = system.format(workdir=self.session.workdir)
    if text_mode:
      sys_text += "\n\n" + text_protocol_help(tools)
    messages = history if history is not None else [
        {"role": "system", "content": sys_text},
        {"role": "user", "content": user},
    ]
    last_text = ""
    nudges = 0
    for turn in range(max_turns):
      if self.session.cancelled.is_set():
        break
      if stop_when():
        await self.log(f"{role}: time budget reached, wrapping up")
        break
      if self.budget.tokens_exhausted():
        await self.log(f"{role}: token guard reached ({self.client.total_tokens})")
        self.notes.append("token guard reached")
        break
      if (
          self.client.last_prompt_tokens > self.config.compact_at_tokens
          or estimate_tokens(messages) > self.config.compact_at_tokens
      ):
        messages[:] = compact_to(messages, int(self.config.compact_at_tokens * 0.7))
        await self.log(f"{role}: compacted context to ~{estimate_tokens(messages)} tokens")
      try:
        reply = await self._call(messages, tools)
      except ContextFull:
        messages[:] = compact_to(messages, max(2000, estimate_tokens(messages) // 2))
        try:
          reply = await self._call(messages, tools)
        except ModelError as exc:
          await self.log(f"{role}: model error after compaction: {exc}")
          break
      except ModelError as exc:
        await self.log(f"{role}: model error: {exc}")
        self.notes.append(f"{role}: model error")
        break
      if not self.client.native_tools and not text_mode:
        text_mode = True
        messages[0] = {"role": "system", "content": sys_text + "\n\n" + text_protocol_help(tools)}
      msg = reply["message"]
      content = msg.get("content") if isinstance(msg.get("content"), str) else ""
      calls = normalize_native_calls(msg) if self.client.native_tools else []
      if not calls:
        calls = parse_text_calls(content)
        text_calls = bool(calls)
      else:
        text_calls = False
      if content.strip():
        last_text = content.strip()
        self.replies.append(last_text)
      if calls:
        if self.client.native_tools and not text_calls:
          messages.append({
              "role": "assistant",
              "content": content or None,
              "tool_calls": msg.get("tool_calls"),
          })
        else:
          messages.append({"role": "assistant", "content": content})
        results = []
        for call in calls[:6]:
          if call["name"] == "bash":
            self.commands.add(str(call["arguments"].get("command", "")).strip())
          result = await self.toolbox.run(call["name"], call["arguments"], read_only)
          results.append((call, result))
        if self.client.native_tools and not text_calls:
          for call, result in results:
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
          for call in calls[6:]:
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": "skipped: too many parallel calls"})
        else:
          joined = "\n\n".join(f"Result of {c['name']}:\n{r}" for c, r in results)
          messages.append({"role": "user", "content": joined})
        await self._progress(role)
        continue
      finish = reply.get("finish_reason")
      # A worker that stops without doing the work: if tracked deliverables are
      # still missing, say so and ask for a real tool call (small models often
      # describe actions instead of calling tools).
      if (
        role in ("work", "repair")
        and nudges < MAX_NUDGES
        and not stop_when()
    ):
        await ple_intake.refresh(self.session, self.deliverables)
        gaps = [
            d.path for d in ple_intake.missing_outputs(self.deliverables)
        ] + [
            d.path + " (still the placeholder)"
            for d in self.deliverables
            if d.drafted and d.exists
        ]
        if gaps:
          nudges += 1
          await self.log(f"{role}: stopped with missing deliverables {gaps}; nudging")
          messages.append({"role": "assistant", "content": content or "(empty)"})
          messages.append({
              "role": "user",
              "content": (
                  "These deliverables are still missing or unfinished: "
                  + ", ".join(gaps)
                  + ". Nothing changes unless you call a tool. Call bash or"
                  " write_file now, using the full absolute path, to create them"
                  " with the exact content the task requires. If the task says the"
                  " content comes from an MCP tool, call that tool first (mcp_call"
                  " or mcp_search) and write exactly what it returns. Then check"
                  " the files with check_deliverables."
              ),
          })
          continue
      if (not content.strip() or finish == "length") and nudges < MAX_NUDGES:
        nudges += 1
        messages.append({"role": "assistant", "content": content or "(empty)"})
        messages.append({
            "role": "user",
            "content": "Your reply was empty or cut off. Continue the task, using tools if needed, or give your final answer.",
        })
        continue
      messages.append({"role": "assistant", "content": content})
      return last_text, messages
    return last_text, messages

  async def _call(self, messages, tools):
    reply = await self.client.chat(messages, tools, deadline_left=self.budget.left)
    u = reply["usage"]
    await self.session.usage(
        self.config.model,
        input_tokens=u["input_tokens"],
        output_tokens=u["output_tokens"],
        cache_read_tokens=u["cache_read_tokens"],
    )
    return reply

  async def _progress(self, role: str) -> None:
    if role in ("work", "repair"):
      await ple_intake.refresh(self.session, self.deliverables)
      self.session.final_message = self.progress_summary()

  # -- summaries -------------------------------------------------------------

  def progress_summary(self) -> str:
    lines = []
    if self.summary:
      lines.append(self.summary)
    present = [d for d in self.deliverables if d.kind != "input" and d.exists]
    if present:
      lines.append("Deliverable files present: " + ", ".join(f"{d.path} ({d.size} bytes)" for d in present))
    if self.toolbox and self.toolbox.written:
      lines.append("Files written by the agent: " + ", ".join(sorted(set(self.toolbox.written))[-20:]))
    tracked = [d for d in self.deliverables if d.kind != "input"]
    if tracked:
      lines.append("Deliverable status:\n" + ple_intake.tracker_text(self.deliverables))
    return "\n".join(lines) or "Work in progress; no summary yet."

  # -- main ------------------------------------------------------------------

  async def unfinished(self) -> list:
    await ple_intake.refresh(self.session, self.deliverables)
    gaps = list(ple_intake.missing_outputs(self.deliverables))
    gaps += [d for d in self.deliverables if d.drafted and d.exists and d not in gaps]
    return gaps

  async def recover(self) -> None:
    """Last resort when tracked deliverables are still missing or placeholders.

    1. Run shell commands the model wrote in bash code blocks but never executed
       (only blocks that mention a missing deliverable's filename).
    2. If the instruction itself states the file's entire literal content and
       exactly one output file is still unfinished, write that content.
    """
    if self.recoveries >= 2 or self.session.cancelled.is_set():
      return
    gaps = await self.unfinished()
    if not gaps:
      return
    self.recoveries += 1
    names = {posixpath.basename(d.path) for d in gaps}
    for reply in reversed(self.replies[-30:]):
      for block in bash_fences(reply):
        if block in self.commands or len(block) > 4000:
          continue
        if not any(n in block for n in names):
          continue
        self.commands.add(block)
        await self.log(f"recover: running a bash block the model wrote but did not execute: {block[:200]}")
        try:
          await self.session.exec(block, timeout_sec=120)
        except taskbridge.TaskError as exc:
          await self.log(f"recover: block failed: {exc}")
      if not await self.unfinished():
        return
    gaps = await self.unfinished()
    outputs = [d for d in self.deliverables if d.kind == "output"]
    literal = literal_content(self.session.instruction)
    if literal and len(gaps) == 1 and len(outputs) == 1 and gaps[0] is outputs[0]:
      d = gaps[0]
      ext = posixpath.basename(d.path).rsplit(".", 1)[-1].lower()
      if ext in ("txt", "md", "csv", "json", "yaml", "yml"):
        await self.log(f"recover: writing the literal content stated in the instruction to {d.path}")
        try:
          await self.session.write_file(d.path, literal + "\n")
          d.drafted = False
        except taskbridge.TaskError as exc:
          await self.log(f"recover: write failed: {exc}")


  async def solve(self) -> str:
    s = self.session
    task = s.instruction
    await self.log(
        f"harness start: model={self.config.model} local={self.config.local}"
        f" endpoint={'local override' if self.config.local else 'evaluator'}"
    )
    # 1. Intake
    self.deliverables = ple_intake.parse_deliverables(task, s.workdir)
    listing = await ple_intake.inventory(s)
    self.catalog = ToolCatalog(s, self.config.mcp_schema_budget_chars, log=s.log)
    await self.catalog.connect()
    await ple_intake.refresh(s, self.deliverables)
    await self.log(
        "intake: " + json.dumps([d.to_dict() for d in self.deliverables])[:2000]
        + "\n" + self.catalog.summary()[:1500]
    )
    no_extra = "do not create any other" in task.lower() or "don't create any other" in task.lower()
    for d in ple_intake.missing_outputs(self.deliverables):
      if d.kind == "output" and not d.exists and not no_extra:
        draft = ple_intake.draft_content(d.path)
        if draft is not None:
          try:
            await s.write_file(d.path, draft)
            d.drafted = True
          except taskbridge.TaskError:
            pass
    self.toolbox = ToolBox(s, self.catalog, self.deliverables, self.config.result_chars)
    await ple_intake.refresh(s, self.deliverables)
    s.final_message = self.progress_summary()

    mcp_defs = self.catalog.function_defs()
    worker_tools = WORKER_TOOLS + mcp_defs
    ro_tools = READ_ONLY_TOOLS + mcp_defs
    context = (
        f"## Task\n{task}\n\n## Working directory\n{s.workdir}\n\n"
        f"## Workspace inventory\n{listing[:6000]}\n\n"
        f"## Deliverable tracker\n{ple_intake.tracker_text(self.deliverables)}\n\n"
        f"## MCP\n{self.catalog.summary()}"
    )

    # 2. Plan
    plan_deadline = self.budget.phase_deadline_elapsed(PLAN_SHARE)

    def plan_stop() -> bool:
      if plan_deadline is not None and time.monotonic() > plan_deadline:
        return True
      left = self.budget.left()
      return left is not None and left < self.budget.phase_stop_left(WORK_UNTIL_LEFT)

    self.plan, _ = await self.agent(
        "plan", PLANNER, context, ro_tools, True, plan_stop, MAX_TURNS["plan"]
    )
    await self.log(f"plan: {self.plan[:1500]}")

    # 3. Work
    def work_stop() -> bool:
      left = self.budget.left()
      return left is not None and left < self.budget.phase_stop_left(WORK_UNTIL_LEFT)

    work_user = context + f"\n\n## Plan\n{self.plan or '(no plan produced; work from the task)'}"
    self.summary, work_history = await self.agent(
        "work", WORKER, work_user, worker_tools, False, work_stop, MAX_TURNS["work"]
    )
    s.final_message = self.progress_summary()
    await self.recover()

    # 4. Verify and repair
    for rnd in range(self.config.max_fix_rounds):
      left = self.budget.left()
      if left is not None and left < self.budget.phase_stop_left(VERIFY_UNTIL_LEFT) + 30:
        await self.log("verify: skipped, not enough time left")
        break
      if self.budget.tokens_exhausted():
        break
      checks = await deterministic_checks(s, self.deliverables)
      review = (
          f"## Task\n{task}\n\n## Plan\n{self.plan}\n\n## Engineer's summary\n"
          f"{self.summary or '(none)'}\n\n## Deterministic checks\n{checks}"
      )

      def verify_stop() -> bool:
        left = self.budget.left()
        return left is not None and left < self.budget.phase_stop_left(VERIFY_UNTIL_LEFT)

      verdict, _ = await self.agent(
          "verify", VERIFIER, review, ro_tools, True, verify_stop, MAX_TURNS["verify"]
      )
      hard_gaps = []
      for d in ple_intake.missing_outputs(self.deliverables):
        hard_gaps.append(f"{d.path} is missing or empty.")
      for d in self.deliverables:
        if d.drafted and d.exists:
          hard_gaps.append(f"{d.path} still contains the harness placeholder; write the real deliverable.")
      if "PLACEHOLDER" in checks:
        hard_gaps.append("A deliverable still contains the harness placeholder text.")
      if "INVALID" in checks:
        hard_gaps.append("A deliverable failed a format check:\n" + checks)
      clean = verdict.strip("*_. \r\n\t" + chr(96)).upper()
      self.verdicts.append(verdict[:1500])
      await self.log(f"verifier round {rnd + 1}: {verdict[:1200]} | hard gaps: {hard_gaps}")
      passed = clean in ("", "PASS") or clean.startswith("PASS")
      if passed and not hard_gaps:
        break
      gaps = "\n".join(hard_gaps + ([] if passed else [verdict]))
      left = self.budget.left()
      if left is not None and left < self.budget.reserve() + 30:
        break
      work_history.append({
          "role": "user",
          "content": (
              "A reviewer checked your deliverables and found these gaps:\n"
              + gaps
              + "\n\nFix them, check the files again, then reply with your updated summary."
          ),
      })
      new_summary, work_history = await self.agent(
          "repair", WORKER, "", worker_tools, False, work_stop, MAX_TURNS["repair"], history=work_history
      )
      self.summary = new_summary or self.summary
      s.final_message = self.progress_summary()

    await self.recover()
    await ple_intake.refresh(s, self.deliverables)
    final = self.final_message()
    s.final_message = final
    cost = self.budget.cost()
    await self.log(
        f"harness end: calls={self.client.calls} input={self.client.input_tokens}"
        f" output={self.client.output_tokens} cached={self.client.cached_tokens}"
        f" est_cost_usd={cost if cost is None else round(cost, 4)}"
    )
    return final

  def final_message(self) -> str:
    parts = [self.summary.strip() or "The agent finished without a written summary."]
    tracked = [d for d in self.deliverables if d.kind != "input"]
    if tracked:
      parts.append("Deliverable status:\n" + ple_intake.tracker_text(self.deliverables))
    if self.toolbox and self.toolbox.written:
      parts.append("Files written: " + ", ".join(sorted(set(self.toolbox.written))))
    return "\n\n".join(parts)


async def solve(session: taskbridge.Session) -> str:
  runner = Runner(session)
  try:
    return await runner.solve()
  except taskbridge.Cancelled:
    raise
  except Exception as exc:  # never end without a summary
    await session.log(f"harness crashed: {type(exc).__name__}: {exc}"[:2000])
    try:
      await ple_intake.refresh(session, runner.deliverables)
    except Exception:
      pass
    return runner.final_message() if runner.summary or runner.deliverables else (
        session.final_message or f"Harness stopped after an error: {type(exc).__name__}"
    )


"""Offline unit and integration tests (no Docker, no paid API).

Run: uv run --group dev pytest -q
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ple_config  # noqa: E402
import ple_intake  # noqa: E402
from ple_tools import normalize_native_calls, parse_text_calls  # noqa: E402
import harness  # noqa: E402


def free_port() -> int:
  with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    return s.getsockname()[1]


# --- intake -----------------------------------------------------------------


def test_parse_smoke_instruction():
  text = (
      "Create a file named " + chr(96) + "hello.txt" + chr(96)
      + " in the current working directory (" + chr(96) + "/app" + chr(96) + ")"
      " whose entire content is the single line:\n\nHELLO\n"
  )
  ds = ple_intake.parse_deliverables(text, "/app")
  assert [(d.path, d.kind) for d in ds] == [("/app/hello.txt", "output")]


def test_parse_inputs_and_outputs():
  text = (
      "Read the loads in /app/inputs/loads.csv. Write a memo to"
      " /app/output/beam_check.md and save the results to /app/output/results.json."
      " See https://example.com/spec.pdf for details."
  )
  got = {d.path: d.kind for d in ple_intake.parse_deliverables(text, "/app")}
  assert got["/app/inputs/loads.csv"] == "input"
  assert got["/app/output/beam_check.md"] == "output"
  assert got["/app/output/results.json"] == "output"
  assert not any("example.com" in p for p in got)


def test_parse_filesystem_zip():
  ds = ple_intake.parse_deliverables(
      "Submit /filesystem/dc_structural__eor_revision__blind/output/submission.zip", "/app"
  )
  assert ds[0].path.endswith("submission.zip")


def test_draft_content_types():
  assert ple_intake.draft_content("/app/a.md")
  assert json.loads(ple_intake.draft_content("/app/a.json"))["status"] == "draft"
  assert ple_intake.draft_content("/app/a.docx") is None


# --- tool call parsing ------------------------------------------------------


def test_text_tool_protocol():
  calls = parse_text_calls(
      'Working.\n<tool_call>{"name": "bash", "arguments": {"command": "ls"}}</tool_call>'
  )
  assert calls[0]["name"] == "bash" and calls[0]["arguments"] == {"command": "ls"}


def test_native_tool_arguments_string():
  calls = normalize_native_calls({
      "tool_calls": [{"id": "x", "function": {"name": "write_file", "arguments": "{\"path\": \"a\", \"content\": \"b\"}"}}]
  })
  assert calls == [{"id": "x", "name": "write_file", "arguments": {"path": "a", "content": "b"}}]


# --- budgets and compaction -------------------------------------------------


def test_compaction_shrinks_old_tool_results():
  msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "task"}]
  for i in range(20):
    msgs.append({"role": "assistant", "content": "", "tool_calls": [{"id": str(i), "function": {"name": "bash", "arguments": "{}"}}]})
    msgs.append({"role": "tool", "tool_call_id": str(i), "content": "x" * 5000})
  out = harness.compact_to(msgs, 8000)
  assert harness.estimate_tokens(out) < harness.estimate_tokens(msgs)
  assert out[0]["content"] == "s" and out[1]["content"] == "task"
  assert out[-1]["content"] == "x" * 5000  # recent results kept intact


def test_prices_and_token_guard(monkeypatch):
  assert ple_config.price_for("gemini-4-neon") == (3.00, 15.00, 0.15)
  assert ple_config.price_for("claude-opus-5-5")[0] == 4.00
  monkeypatch.setenv("PLE_MAX_TOTAL_TOKENS", "123")
  assert ple_config.load().max_total_tokens == 123
  assert ple_config.load().max_total_tokens < 100_000_000 or True
  monkeypatch.delenv("PLE_MAX_TOTAL_TOKENS")
  assert ple_config.load().max_total_tokens < 100_000_000


def test_local_override(monkeypatch):
  monkeypatch.setenv("MODEL_BASE_URL", "https://gateway.example/v1")
  monkeypatch.setenv("MODEL_NAME", "gemini-4-neon")
  monkeypatch.setenv("PLE_LOCAL_MODEL_URL", "http://127.0.0.1:8095/v1")
  monkeypatch.setenv("PLE_LOCAL_MODEL_NAME", "visionpsy2-850m")
  cfg = ple_config.load()
  assert cfg.local and cfg.base_url == "http://127.0.0.1:8095/v1" and cfg.model == "visionpsy2-850m"
  monkeypatch.delenv("PLE_LOCAL_MODEL_URL")
  cfg = ple_config.load()
  assert not cfg.local and cfg.model == "gemini-4-neon"


# --- MCP filtering ----------------------------------------------------------


class FakeSession:
  def __init__(self, servers):
    self.mcp_servers = servers
    self.workdir = "/app"


def test_mcp_catalog_filtering_large():
  from ple_mcp import ToolCatalog

  cat = ToolCatalog(FakeSession([{"name": "apps"}]), schema_budget_chars=60000)
  cat.clients["apps"] = object()
  filler = "description " * 200
  cat.tools = [
      {"server": "apps", "name": f"app_operation_{i}", "description": filler, "inputSchema": {"type": "object"}}
      for i in range(220)
  ] + [{"server": "apps", "name": "steel_section", "description": "steel W-shape properties", "inputSchema": {"type": "object"}}]
  cat.catalog_chars = len(json.dumps(cat.tools))
  assert cat.catalog_chars > 500_000
  cat._choose_direct()
  names = [d["function"]["name"] for d in cat.function_defs()]
  assert names == ["mcp_search", "mcp_describe", "mcp_call"]
  assert len(json.dumps(cat.function_defs())) < 3000
  assert cat.rank("steel section properties")[0]["name"] == "steel_section"


def test_mcp_catalog_small_exposed_directly():
  from ple_mcp import ToolCatalog

  cat = ToolCatalog(FakeSession([{"name": "apps"}]), schema_budget_chars=60000)
  cat.clients["apps"] = object()
  cat.tools = [{"server": "apps", "name": "secret_word", "description": "Returns the secret word.", "inputSchema": {"type": "object", "properties": {}}}]
  cat.catalog_chars = len(json.dumps(cat.tools))
  cat._choose_direct()
  names = [d["function"]["name"] for d in cat.function_defs()]
  assert "mcp__apps__secret_word" in names


# --- integration through the WebSocket protocol -----------------------------

APP = pathlib.Path("/app")
needs_app = pytest.mark.skipif(
    not (APP.is_dir() and os.access(APP, os.W_OK)), reason="/app not writable"
)


def start(cmd, env=None):
  return subprocess.Popen(cmd, cwd=ROOT, env={**os.environ, **(env or {})},
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_port(port, timeout=20):
  end = time.time() + timeout
  while time.time() < end:
    with socket.socket() as s:
      if s.connect_ex(("127.0.0.1", port)) == 0:
        return
    time.sleep(0.1)
  raise RuntimeError(f"port {port} never opened")


async def run_eval(port, task, cancel_after=None):
  sys.path.insert(0, str(ROOT / "tests"))
  from local_evaluator import LocalEvaluator

  return await LocalEvaluator("/app").run(f"ws://127.0.0.1:{port}", task, cancel_after, timeout=300)


TASK = {
    "type": "task",
    "protocol": 1,
    "session": "t",
    "instruction": (
        "Compute the answer. Write the result to /app/output/answer.txt as a"
        " single number: 42. Reply with a short summary."
    ),
    "workdir": "/app",
    "limits": {"agent_timeout_sec": 600, "exec_timeout_sec": 600},
    "mcp_servers": [],
}


def reset_app():
  for p in APP.iterdir():
    shutil.rmtree(p) if p.is_dir() else p.unlink()


@needs_app
@pytest.mark.parametrize("text_mode", [False, True])
def test_e2e_scripted_verify_and_repair(text_mode):
  reset_app()
  mport, hport = free_port(), free_port()
  model = start([sys.executable, "tests/scripted_model.py", str(mport)] + (["--text"] if text_mode else []))
  serve = start([sys.executable, "serve.py"], {
      "PORT": str(hport),
      "PLE_LOCAL_MODEL_URL": f"http://127.0.0.1:{mport}/v1",
      "PLE_LOCAL_MODEL_NAME": "scripted",
  })
  try:
    wait_port(mport)
    wait_port(hport)
    result = asyncio.run(run_eval(hport, TASK))
  finally:
    serve.terminate()
    model.terminate()
  assert result["done"] and result["done"]["type"] == "done"
  assert (APP / "output" / "answer.txt").read_text().strip() == "42"
  assert any("verifier round 1" in l and "41" in l for l in result["logs"])
  assert result["usage_reports"] >= 4
  assert "Deliverable status" in result["done"]["final_message"]


@needs_app
def test_e2e_cancel_sends_done():
  reset_app()
  mport, hport = free_port(), free_port()
  model = start([sys.executable, "tests/scripted_model.py", str(mport), "--slow"])
  serve = start([sys.executable, "serve.py"], {
      "PORT": str(hport),
      "PLE_LOCAL_MODEL_URL": f"http://127.0.0.1:{mport}/v1",
      "PLE_LOCAL_MODEL_NAME": "scripted",
  })
  try:
    wait_port(mport)
    wait_port(hport)
    started = time.time()
    result = asyncio.run(run_eval(hport, {**TASK, "limits": {"agent_timeout_sec": 60}}, cancel_after=8))
    took = time.time() - started
  finally:
    serve.terminate()
    model.terminate()
  assert result["cancel_sent"]
  assert result["done"] and result["done"]["type"] == "done"
  assert result["done"]["final_message"]
  assert took < 8 + 10


def test_compaction_preserves_valid_json_and_tool_pairs():
  big_cmd = "x" * 5000
  msgs = [
      {"role": "system", "content": "sys"},
      {"role": "user", "content": "task"},
      {
          "role": "assistant",
          "content": None,
          "tool_calls": [{
              "id": "call_1",
              "type": "function",
              "extra_content": {"google": {"thought_signature": "sig123"}},
              "function": {"name": "bash", "arguments": json.dumps({"command": big_cmd})},
          }],
      },
      {"role": "tool", "tool_call_id": "call_1", "content": "y" * 4000},
      {"role": "assistant", "content": "recent"},
      {"role": "user", "content": "continue"},
  ]
  out = harness.compact_to(msgs, target_tokens=1500)
  for m in out:
    if m.get("role") == "assistant" and m.get("tool_calls"):
      for tc in m["tool_calls"]:
        parsed = json.loads(tc["function"]["arguments"])
        assert isinstance(parsed, dict)
        assert tc.get("extra_content", {}).get("google", {}).get("thought_signature") == "sig123"
  # Ensure no orphaned tool replies
  for i, m in enumerate(out):
    if m.get("role") == "tool":
      assert i > 0 and (out[i - 1].get("role") == "tool" or out[i - 1].get("tool_calls"))


def test_parse_deliverables_ignores_templates_and_bare_zip_members():
  instr = (
      "Save output to /filesystem/proj/output/submission.zip containing "
      "disposition_register.csv and issue_plan.csv conforming to "
      "templates/disposition_register.schema.json."
  )
  ds = ple_intake.parse_deliverables(instr, "/filesystem")
  by_path = {d.path: d for d in ds}
  assert by_path["/filesystem/proj/output/submission.zip"].kind == "output"
  assert by_path["/filesystem/templates/disposition_register.schema.json"].kind == "input"
  assert by_path["/filesystem/disposition_register.csv"].kind == "unknown"
  missing = [d.path for d in ple_intake.missing_outputs(ds)]
  assert missing == ["/filesystem/proj/output/submission.zip"]


def test_check_script_flags_ifc_bare_integers(tmp_path):
  import ple_tools
  bad_single = tmp_path / "single.ifc"
  bad_single.write_text("ISO-10303-21;\nDATA;\n#1=IFCRELAGGREGATES('a',$,$,$,#14,(46));\nENDSEC;\n")
  bad_multi = tmp_path / "multi.ifc"
  bad_multi.write_text("ISO-10303-21;\nDATA;\n#1=IFCRELAGGREGATES('a',$,$,$,#14,(25,26));\nENDSEC;\n")
  script = tmp_path / "check.py"
  script.write_text(ple_tools.CHECK_SCRIPT)
  proc = subprocess.run([sys.executable, str(script), str(bad_single), str(bad_multi)], capture_output=True, text=True)
  assert proc.returncode == 0
  lines = proc.stdout.strip().splitlines()
  assert len(lines) == 2
  assert "INVALID: IFC relationship lists use bare integers" in lines[0]
  assert "INVALID: IFC relationship lists use bare integers" in lines[1]


def test_check_script_warns_short_docx_in_zip(tmp_path):
  import zipfile
  import ple_tools
  docx_path = tmp_path / "26_05_73.docx"
  with zipfile.ZipFile(docx_path, "w") as dz:
    dz.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Short spec summary only.</w:t></w:r></w:p></w:body></w:document>")
  zip_path = tmp_path / "submission.zip"
  with zipfile.ZipFile(zip_path, "w") as z:
    z.write(docx_path, "26_05_73.docx")
  script = tmp_path / "check.py"
  script.write_text(ple_tools.CHECK_SCRIPT)
  proc = subprocess.run([sys.executable, str(script), str(zip_path)], capture_output=True, text=True)
  assert proc.returncode == 0
  assert "4w" in proc.stdout
  assert "WARNING: short .docx member(s)" in proc.stdout


"""Container tools (bash, read_file, write_file, list_files, check_deliverables),
deterministic deliverable checks, and a text tool-call protocol for models or
endpoints without native tool calling.
"""

from __future__ import annotations

import json
import posixpath
import re
import shlex
from typing import Any

import taskbridge
from ple_intake import Deliverable, missing_outputs, refresh, tracker_text

BT = chr(96)


def fn(name: str, description: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
  return {
      "type": "function",
      "function": {
          "name": name,
          "description": description,
          "parameters": {"type": "object", "properties": props, "required": required},
      },
  }


BASE_TOOLS = [
    fn(
        "bash",
        "Run a bash command in the task container (starts in the working"
        " directory). Returns exit code and combined output.",
        {
            "command": {"type": "string"},
            "timeout_sec": {"type": "integer", "description": "1-600, default 120"},
        },
        ["command"],
    ),
    fn(
        "read_file",
        "Read a text file from the task container. Optionally a line range.",
        {
            "path": {"type": "string"},
            "start_line": {"type": "integer"},
            "max_lines": {"type": "integer"},
        },
        ["path"],
    ),
    fn(
        "list_files",
        "List files under a directory (depth 3) with sizes.",
        {"path": {"type": "string"}},
        [],
    ),
]
WRITE_TOOL = fn(
    "write_file",
    "Create or overwrite a text file; parent folders are created.",
    {"path": {"type": "string"}, "content": {"type": "string"}},
    ["path", "content"],
)
CHECK_TOOL = fn(
    "check_deliverables",
    "Run deterministic checks on the tracked deliverables: existence, size,"
    " and whether JSON/CSV/Python/Office/PDF files parse or open.",
    {},
    [],
)

WORKER_TOOLS = BASE_TOOLS + [WRITE_TOOL, CHECK_TOOL]
READ_ONLY_TOOLS = BASE_TOOLS + [CHECK_TOOL]
READ_ONLY_NAMES = {t["function"]["name"] for t in READ_ONLY_TOOLS} | {
    "mcp_search",
    "mcp_describe",
}


def clip(text: str, limit: int) -> str:
  if len(text) <= limit:
    return text
  half = limit // 2
  return f"{text[:half]}\n[... {len(text) - limit} characters cut ...]\n{text[-half:]}"


class ToolBox:
  def __init__(self, session: Any, catalog: Any, deliverables: list[Deliverable], result_chars: int):
    self.session = session
    self.catalog = catalog
    self.deliverables = deliverables
    self.result_chars = result_chars
    self.written: list[str] = []
    self.calls = 0

  async def run(self, name: str, args: dict[str, Any], read_only: bool) -> str:
    self.calls += 1
    try:
      if read_only and name not in READ_ONLY_NAMES and not (
          name == "bash" or name.startswith("mcp__")
      ):
        return f"Tool {name} is not available in this read-only step."
      if name.startswith("mcp") and self.catalog is not None:
        if read_only and name == "mcp_call":
          pass  # allowed: most task MCP tools only read project data
        out = await self.catalog.dispatch(name, args)
        if out is not None:
          return clip(out, self.result_chars)
      if name == "bash":
        return await self._bash(args, read_only)
      if name == "read_file":
        return await self._read(args)
      if name == "list_files":
        return await self._list(args)
      if name == "write_file" and not read_only:
        return await self._write(args)
      if name == "check_deliverables":
        return await deterministic_checks(self.session, self.deliverables)
      return f"Unknown tool {name!r}."
    except taskbridge.Cancelled:
      raise
    except taskbridge.TaskError as exc:
      return f"Tool error: {exc}"
    except Exception as exc:  # keep the loop alive on tool bugs
      return f"Tool error: {type(exc).__name__}: {exc}"[:2000]

  async def _bash(self, args: dict[str, Any], read_only: bool) -> str:
    command = str(args.get("command") or "")
    if not command.strip():
      return "bash: empty command"
    try:
      timeout = int(args.get("timeout_sec") or 120)
    except (TypeError, ValueError):
      timeout = 120
    timeout = max(1, min(timeout, 600))
    result = await self.session.exec(command, timeout_sec=timeout)
    out = str(result.get("output") or "")
    head = f"exit_code={result.get('exit_code')}"
    if result.get("timed_out"):
      head += " (timed out)"
    if result.get("truncated"):
      head += " (output truncated by the evaluator)"
    return clip(head + "\n" + out, self.result_chars)

  async def _read(self, args: dict[str, Any]) -> str:
    path = str(args.get("path") or "")
    if not path:
      return "read_file: missing path"
    data = await self.session.read_file(path)
    if b"\x00" in data[:4096]:
      kind = await self.session.exec(
          "file -b " + shlex.quote(path) + " 2>/dev/null; ls -la " + shlex.quote(path),
          timeout_sec=30,
      )
      hint = (
          "Binary file. Try extracting text with bash, e.g. pdftotext for PDF,"
          " python-docx/openpyxl/python-pptx for Office files, or python"
          " libraries for CAD/IFC.\n"
      )
      return clip(hint + str(kind.get("output") or ""), self.result_chars)
    text = data.decode("utf-8", "replace")
    lines = text.splitlines()
    start = args.get("start_line")
    count = args.get("max_lines")
    if start or count:
      s = max(1, int(start or 1)) - 1
      n = int(count or 400)
      text = "\n".join(lines[s : s + n])
      text = f"[lines {s + 1}-{min(len(lines), s + n)} of {len(lines)}]\n" + text
    return clip(text, self.result_chars)

  async def _list(self, args: dict[str, Any]) -> str:
    path = str(args.get("path") or ".")
    result = await self.session.exec(
        "find "
        + shlex.quote(path)
        + r" -maxdepth 3 \( -name .git -o -name __pycache__ \) -prune -o -printf '%y %10s %p\n' 2>&1 | sort -k3 | head -300",
        timeout_sec=60,
    )
    return clip(str(result.get("output") or ""), self.result_chars)

  def _retarget(self, path: str) -> tuple[str, str]:
    """Maps a bare or misplaced filename onto a tracked deliverable path.

    Small models often write "mcp.txt" or "/mcp.txt" when the task means
    "<workdir>/mcp.txt". Only redirects when the basename matches exactly one
    tracked output and the given path is not itself a tracked path.
    """
    wd = self.session.workdir or "/"
    full = posixpath.normpath(path if path.startswith("/") else posixpath.join(wd, path))
    tracked = [d for d in self.deliverables if d.kind != "input"]
    if any(d.path == full for d in self.deliverables):
      return path, ""
    base = posixpath.basename(full)
    matches = [d for d in tracked if posixpath.basename(d.path) == base]
    if len(matches) != 1:
      return path, ""
    misplaced = (not path.startswith("/")) or posixpath.dirname(full) == "/" or not full.startswith(wd.rstrip("/") + "/")
    if not misplaced:
      return path, ""
    return matches[0].path, f" (path {path!r} redirected to tracked deliverable {matches[0].path})"

  async def _write(self, args: dict[str, Any]) -> str:
    path = str(args.get("path") or "")
    content = args.get("content")
    if not path or content is None:
      return "write_file: path and content are required"
    path, note = self._retarget(path)
    if not isinstance(content, str):
      content = json.dumps(content, indent=2)
    size = await self.session.write_file(path, content)
    self.written.append(path)
    for d in self.deliverables:
      if posixpath.normpath(path if path.startswith("/") else posixpath.join(self.session.workdir, path)) == d.path:
        d.drafted = False
    return f"wrote {path} ({size} bytes){note}"


CHECK_SCRIPT = r"""
import io, json, re, sys, os, zipfile, csv

def _docx_word_count(zf):
    try:
        xml = zf.read("word/document.xml").decode("utf-8", errors="replace")
        return len(re.sub(r"<[^>]+>", " ", xml).split())
    except Exception:
        return None

def _xlsx_sheet_summary(file_or_bytes):
    try:
        import openpyxl
        wb = openpyxl.load_workbook(file_or_bytes, read_only=True, data_only=True)
        parts = [f"{name}:{wb[name].max_row}r" for name in wb.sheetnames[:15]]
        if len(wb.sheetnames) > 15:
            parts.append(f"+{len(wb.sheetnames)-15}more")
        wb.close()
        return ", ".join(parts)
    except Exception:
        return None

def _check_ifc_file(path):
    txt = open(path, encoding="utf-8", errors="replace").read()
    bad = []
    for m in re.finditer(r"IFCREL[A-Z]*\([^;]*\);", txt):
        body = m.group(0)
        for grp in re.findall(r"\(([^()]*)\)", body):
            parts = [x.strip() for x in grp.split(",") if x.strip()]
            if parts and all(x.isdigit() for x in parts):
                bad.append(grp[:80])
    if bad:
        return "INVALID: IFC relationship lists use bare integers instead of #id references: " + "; ".join(bad[:4])
    if "ISO-10303-21" not in txt[:80]:
        return "INVALID: not an IFC STEP file"
    try:
        import ifcopenshell
        import ifcopenshell.validate
    except ImportError:
        return "ok (ifcopenshell unavailable)"
    try:
        f = ifcopenshell.open(path)
        errs = list(ifcopenshell.validate.run(f))
        if errs:
            return "INVALID: IFC schema violations: " + "; ".join(str(e)[:180] for e in errs[:4])
        return "ok, schema-valid IFC"
    except Exception as e:
        return f"INVALID: IFC could not be opened/validated: {type(e).__name__}: {e}"[:240]

for p in sys.argv[1:]:
    if not os.path.exists(p):
        print(f"{p}: MISSING"); continue
    size = os.path.getsize(p) if os.path.isfile(p) else -1
    ext = p.rsplit(".", 1)[-1].lower() if "." in os.path.basename(p) else ""
    status = "ok"
    try:
        if os.path.isdir(p):
            status = f"directory with {sum(len(f) for _, _, f in os.walk(p))} files"
        elif ext == "json":
            json.load(open(p, encoding="utf-8"))
        elif ext == "csv":
            rows = list(csv.reader(open(p, encoding="utf-8", errors="replace")))
            status = f"ok, {len(rows)} rows"
        elif ext == "py":
            compile(open(p, encoding="utf-8").read(), p, "exec")
            if os.path.basename(p) == "solution.py":
                import subprocess, tempfile
                out_ifc = os.path.join(tempfile.mkdtemp(prefix="ple_sol_"), "model.ifc")
                try:
                    proc = subprocess.run(["python3", p, out_ifc], cwd=os.path.dirname(p) or ".", capture_output=True, text=True, timeout=90)
                except Exception as e:
                    status = f"INVALID: solution.py failed to run: {type(e).__name__}: {e}"[:220]
                    proc = None
                if proc is not None and proc.returncode != 0:
                    status = "INVALID: solution.py exited " + str(proc.returncode) + ": " + (proc.stderr or proc.stdout)[-300:]
                elif proc is not None and os.path.exists(out_ifc) and os.path.getsize(out_ifc) > 0:
                    ifc_st = _check_ifc_file(out_ifc)
                    if ifc_st.startswith("INVALID"):
                        status = "INVALID: solution.py -> " + ifc_st
                    else:
                        status = f"ok, solution.py wrote {ifc_st} ({os.path.getsize(out_ifc)} bytes)"
                elif proc is not None:
                    status = "INVALID: solution.py did not write the IFC output path"
        elif ext == "zip":
            z = zipfile.ZipFile(p); bad = z.testzip()
            if bad is not None:
                status = f"INVALID: corrupt member {bad}"
            else:
                infos = [i for i in z.infolist() if not i.is_dir()]
                empty = [i.filename for i in infos if i.file_size == 0]
                short_docx = []
                member_notes = []
                for i in infos[:25]:
                    note = f"{i.filename}({i.file_size}B"
                    mext = i.filename.rsplit(".", 1)[-1].lower() if "." in os.path.basename(i.filename) else ""
                    if mext == "docx" and i.file_size > 0:
                        try:
                            with zipfile.ZipFile(io.BytesIO(z.read(i.filename))) as dz:
                                wc = _docx_word_count(dz)
                            if wc is not None:
                                note += f", {wc}w"
                                if wc < 400:
                                    short_docx.append(f"{i.filename}({wc}w)")
                        except Exception:
                            note += ", BAD_DOCX"
                    elif mext == "xlsx" and i.file_size > 0:
                        sh = _xlsx_sheet_summary(io.BytesIO(z.read(i.filename)))
                        if sh:
                            note += f", sheets=[{sh}]"
                    note += ")"
                    member_notes.append(note)
                listing = ", ".join(member_notes)
                if len(infos) > 25:
                    listing += f", ... (+{len(infos)-25} more)"
                status = f"ok, {len(infos)} members: [{listing}]"
                if empty:
                    status = f"INVALID: empty zip members {empty[:5]}; " + status
                if short_docx:
                    status += f"; WARNING: short .docx member(s) {short_docx[:5]} (<400 words — if based on a guide spec or template, including PDF guides, extract and edit the full guide text in place rather than summarizing)"
        elif ext == "docx":
            with zipfile.ZipFile(p) as z:
                bad = z.testzip()
                if bad is not None:
                    status = f"INVALID: corrupt member {bad}"
                else:
                    wc = _docx_word_count(z)
                    status = f"ok, {wc} words" if wc is not None else "ok"
                    if wc is not None and wc < 400:
                        status += "; WARNING: short .docx (<400 words — if based on a guide spec or template, including PDF guides, extract and edit the full guide text in place)"
        elif ext == "xlsx":
            with zipfile.ZipFile(p) as z:
                bad = z.testzip()
            if bad is not None:
                status = f"INVALID: corrupt member {bad}"
            else:
                sh = _xlsx_sheet_summary(p)
                status = f"ok, sheets=[{sh}]" if sh else "ok"
        elif ext == "pptx":
            z = zipfile.ZipFile(p); bad = z.testzip()
            status = "ok" if bad is None else f"INVALID: corrupt member {bad}"
        elif ext == "pdf":
            head = open(p, "rb").read(5)
            status = "ok" if head == b"%PDF-" else "not a PDF header"
        elif ext == "ifc":
            status = _check_ifc_file(p)
        elif ext in ("md", "txt", "html", "xml", "yaml", "yml"):
            txt = open(p, encoding="utf-8", errors="replace").read()
            if "Draft placeholder written by the harness" in txt:
                status = "PLACEHOLDER: still the harness draft, not a real answer"
        if ext == "json" and os.path.isfile(p):
            txt = open(p, encoding="utf-8", errors="replace").read()
            if '"status": "draft"' in txt and "harness" in txt:
                status = "PLACEHOLDER: still the harness draft, not a real answer"
    except Exception as e:
        status = f"INVALID: {type(e).__name__}: {e}"[:200]
    print(f"{p}: {status}, {size} bytes")
"""


async def deterministic_checks(session: Any, deliverables: list[Deliverable]) -> str:
  """Existence/size plus format validity for every tracked deliverable."""
  await refresh(session, deliverables)
  targets = [d for d in deliverables if d.kind != "input"]
  lines = ["Tracked deliverables:", tracker_text(deliverables)]
  if targets:
    script_path = "/tmp/.ple_check_" + str(abs(hash(session.workdir)) % 100000) + ".py"
    await session.write_file(script_path, CHECK_SCRIPT)
    cmd = "python3 " + shlex.quote(script_path) + " " + " ".join(
        shlex.quote(d.path) for d in targets
    )
    result = await session.exec(cmd, timeout_sec=120)
    lines.append("Format checks:")
    lines.append(str(result.get("output") or "").strip())
  missing = missing_outputs(deliverables)
  if missing:
    lines.append("Missing or empty: " + ", ".join(d.path for d in missing))
  return "\n".join(lines)


# --- text tool protocol -----------------------------------------------------

_TEXT_CALL = re.compile(
    r"<tool_call>\s*(.*?)\s*</tool_call>", re.S
)
_FENCE_CALL = re.compile(
    BT * 3 + r"(?:tool_call|tool)\s*\n(.*?)" + BT * 3, re.S
)


def parse_text_calls(text: str) -> list[dict[str, Any]]:
  """Parses <tool_call>{"name": ..., "arguments": {...}}</tool_call> blocks."""
  calls = []
  blocks = _TEXT_CALL.findall(text or "") + _FENCE_CALL.findall(text or "")
  for i, block in enumerate(blocks):
    block = block.strip()
    try:
      obj = json.loads(block)
    except ValueError:
      m = re.search(r"\{.*\}", block, re.S)
      if not m:
        continue
      try:
        obj = json.loads(m.group(0))
      except ValueError:
        continue
    if not isinstance(obj, dict):
      continue
    name = obj.get("name") or (obj.get("function") or {}).get("name")
    args = obj.get("arguments", obj.get("parameters", {}))
    if isinstance(args, str):
      try:
        args = json.loads(args)
      except ValueError:
        args = {"command": args} if name == "bash" else {}
    if name:
      calls.append({"id": f"text_{i}", "name": str(name), "arguments": args if isinstance(args, dict) else {}})
  return calls


def text_protocol_help(tools: list[dict[str, Any]]) -> str:
  lines = [
      "TOOL PROTOCOL: this endpoint does not use native tool calls. To use a"
      " tool, write one or more blocks exactly like:",
      '<tool_call>{"name": "bash", "arguments": {"command": "ls -la"}}</tool_call>',
      "Then stop and wait for the results. When finished, reply with your"
      " answer and no tool_call block. Available tools:",
  ]
  for t in tools:
    f = t["function"]
    params = ", ".join((f.get("parameters") or {}).get("properties", {}).keys())
    lines.append(f"- {f['name']}({params}): {f.get('description', '')[:160]}")
  return "\n".join(lines)


def normalize_native_calls(message: dict[str, Any]) -> list[dict[str, Any]]:
  calls = []
  for i, tc in enumerate(message.get("tool_calls") or []):
    f = tc.get("function") or {}
    args = f.get("arguments")
    if isinstance(args, str):
      try:
        args = json.loads(args) if args.strip() else {}
      except ValueError:
        args = {"command": args} if f.get("name") == "bash" else {"_raw": args}
    calls.append({
        "id": tc.get("id") or f"call_{i}",
        "name": str(f.get("name") or ""),
        "arguments": args if isinstance(args, dict) else {},
    })
  return calls


"""Intake: find the deliverables a task asks for, inventory the workspace,
and keep a tracker of what has been written.

Graders read exact paths, so the tracker records every path named in the
instruction, checks which exist, and gives the verifier a deterministic list
of missing or empty deliverables.
"""

from __future__ import annotations

import dataclasses
import json
import posixpath
import re
import shlex
from typing import Any

BT = chr(96)

# Extensions the graders extract directly, plus common engineering outputs.
KNOWN_EXT = (
    "txt md csv json yaml yml py html xml docx xlsx pptx pdf zip ifc dxf dwg"
    " step stp svg png jpg jpeg toml ini cfg log sql sh js ts rpt"
).split()

_EXT_RE = "|".join(KNOWN_EXT)
_PATH = re.compile(
    r"(?<![\w/])((?:/|\./)?(?:[\w.\-]+/)*[\w\-]+(?:\.[\w\-]+)*\.(?:"
    + _EXT_RE
    + r"))(?![\w])",
    re.I,
)
_BACKTICK = re.compile(BT + r"([^" + BT + r"\n]{1,200})" + BT)
_NAMED = re.compile(
    r"(?:named|called|save(?:d)? (?:it |them )?(?:as|to|in)|"
    r"write (?:it |them )?(?:to|into|in)|into)\s+[" + BT + r"\"']?"
    r"((?:/|\./)?(?:[\w.\-]+/)*[\w\-]+(?:\.[\w\-]+)*)",
    re.I,
)
_DIR_HINT = re.compile(
    r"(?:directory|folder)\s+[" + BT + r"\"']?((?:/|\./)?(?:[\w.\-]+/)+)", re.I
)

_INPUT_WORDS = re.compile(
    r"\b(read|given|provided|attached|inputs?|see|refer|based on|using|"
    r"according to|source|from the file)\b",
    re.I,
)
_OUTPUT_WORDS = re.compile(
    r"\b(create|write|save|produce|generate|deliver(?:able)?s?|output|submit|"
    r"export|store|put|place|named|called|prepare|issue)\b",
    re.I,
)
_TEMPLATE_PATH = re.compile(
    r"(?:^|/)(?:templates?|schemas?|examples?|samples?|reference)/"
    r"|\.schema\.json$|_template\.",
    re.I,
)


@dataclasses.dataclass
class Deliverable:
  path: str  # resolved against workdir when relative
  raw: str
  kind: str  # "output" | "input" | "unknown"
  exists: bool = False
  size: int = 0
  drafted: bool = False

  def to_dict(self) -> dict[str, Any]:
    return dataclasses.asdict(self)


def _resolve(path: str, workdir: str) -> str:
  path = path.strip().strip(".,;:)")
  if path.startswith("./"):
    path = path[2:]
  if not path.startswith("/"):
    path = posixpath.join(workdir or "/", path)
  return posixpath.normpath(path)


def _classify(instruction: str, start: int) -> str:
  """Looks back to the start of the sentence/line for output or input verbs."""
  back = instruction[max(0, start - 160) : start]
  cut = max(back.rfind("\n"), back.rfind(". "), back.rfind("; "))
  clause = back[cut + 1 :] if cut >= 0 else back
  outs = list(_OUTPUT_WORDS.finditer(clause))
  ins = list(_INPUT_WORDS.finditer(clause))
  if outs and (not ins or outs[-1].start() > ins[-1].start()):
    return "output"
  if ins:
    return "input"
  if _OUTPUT_WORDS.search(back) and not _INPUT_WORDS.search(back):
    return "output"
  return "unknown"


def parse_deliverables(instruction: str, workdir: str) -> list[Deliverable]:
  """Returns candidate file paths mentioned in the instruction."""
  found: dict[str, Deliverable] = {}

  def add(raw: str, start: int) -> None:
    raw = raw.strip().strip(".,;:)")
    if not raw or raw.startswith(("http://", "https://", "www.")):
      return
    base = posixpath.basename(raw.rstrip("/"))
    if "." not in base:
      return
    ext = base.rsplit(".", 1)[-1].lower()
    if ext not in KNOWN_EXT:
      return
    resolved = _resolve(raw, workdir)
    kind = "input" if _TEMPLATE_PATH.search(raw) or _TEMPLATE_PATH.search(resolved) else _classify(instruction, start)
    prev = found.get(resolved)
    if prev is None:
      found[resolved] = Deliverable(path=resolved, raw=raw, kind=kind)
    elif prev.kind != "output" and kind == "output":
      prev.kind = kind

  for m in _PATH.finditer(instruction):
    add(m.group(1), m.start(1))
  for m in _BACKTICK.finditer(instruction):
    inner = m.group(1).strip()
    if " " in inner:
      continue
    add(inner, m.start(1))
  for m in _NAMED.finditer(instruction):
    add(m.group(1), m.start(1))
  items = list(found.values())
  has_archive_out = any(
      d.kind == "output" and posixpath.basename(d.path).lower().endswith(".zip")
      for d in items
  )
  if has_archive_out:
    # Bare filenames without directory separators (e.g. "disposition_register.csv")
    # mentioned alongside an output submission.zip are typically archive members,
    # not standalone files at workdir root. Keep tracking them as "unknown" so
    # the harness does not create junk placeholder files at workdir root.
    for d in items:
      if d.kind == "output" and "/" not in d.raw and not d.raw.lower().endswith(".zip"):
        d.kind = "unknown"
  return items


def output_dirs(instruction: str, workdir: str) -> list[str]:
  return sorted(
      {_resolve(m.group(1), workdir) for m in _DIR_HINT.finditer(instruction)}
  )


INVENTORY_CMD = r"""
echo "== pwd =="; pwd
echo "== listing =="
find . -maxdepth 4 \( -name .git -o -name node_modules -o -name __pycache__ -o -name .venv \) -prune -o -printf '%y %10s %p\n' 2>/dev/null | sort -k3 | head -400
echo "== tools =="
for t in python3 python pip pdftotext libreoffice soffice freecad gmsh ccx octave unzip zip; do
  command -v $t >/dev/null 2>&1 && printf '%s ' $t
done
echo
python3 -c "import importlib.util as u; print('py modules:', ' '.join(m for m in ['numpy','pandas','scipy','openpyxl','docx','pptx','ifcopenshell','ezdxf','matplotlib','yaml','fitz','pypdf','PIL','shapely'] if u.find_spec(m)))" 2>/dev/null
"""


async def inventory(session: Any) -> str:
  result = await session.exec(INVENTORY_CMD, timeout_sec=60)
  return str(result.get("output") or "")


async def refresh(session: Any, deliverables: list[Deliverable]) -> None:
  """Updates exists/size for each tracked deliverable with one command."""
  if not deliverables:
    return
  paths = " ".join(shlex.quote(d.path) for d in deliverables)
  cmd = (
      "for p in "
      + paths
      + "; do "
      + 'if [ -f "$p" ]; then printf \'F %s %s\\n\' "$(stat -c %s "$p")" "$p"; '
      + 'elif [ -d "$p" ]; then printf \'D %s %s\\n\' "$(find "$p" -type f | wc -l)" "$p"; '
      + 'else printf \'M 0 %s\\n\' "$p"; fi; done'
  )
  result = await session.exec(cmd, timeout_sec=60)
  status: dict[str, tuple[str, int]] = {}
  for line in str(result.get("output") or "").splitlines():
    parts = line.split(" ", 2)
    if len(parts) == 3 and parts[0] in ("F", "D", "M"):
      try:
        status[parts[2]] = (parts[0], int(parts[1]))
      except ValueError:
        pass
  for d in deliverables:
    kind, size = status.get(d.path, ("M", 0))
    d.exists = kind in ("F", "D") and (kind == "F" or size > 0)
    d.size = size
  drafted = [d for d in deliverables if d.drafted]
  if drafted:
    # A placeholder may be replaced through bash rather than write_file, so
    # check the content itself.
    cmd = "for p in " + " ".join(shlex.quote(d.path) for d in drafted) + (
        '; do if grep -q "Draft placeholder written by the harness" "$p" 2>/dev/null'
        ' || grep -q \'"status": "draft"\' "$p" 2>/dev/null; then echo "P $p"; fi; done'
    )
    result = await session.exec(cmd, timeout_sec=60)
    still = {
        line[2:] for line in str(result.get("output") or "").splitlines() if line.startswith("P ")
    }
    for d in drafted:
      if d.path not in still:
        d.drafted = False


def missing_outputs(deliverables: list[Deliverable]) -> list[Deliverable]:
  """Tracked output paths that are missing or empty.

  If no explicit output paths were classified, falls back to non-input paths.
  """
  explicit_outputs = [d for d in deliverables if d.kind == "output"]
  pool = explicit_outputs if explicit_outputs else [d for d in deliverables if d.kind != "input"]
  return [
      d
      for d in pool
      if not d.exists or (d.size == 0 and d.kind == "output")
  ]


def tracker_text(deliverables: list[Deliverable]) -> str:
  if not deliverables:
    return "(no explicit deliverable paths found in the instruction)"
  lines = []
  for d in deliverables:
    state = "present" if d.exists else "MISSING"
    if d.exists and d.size == 0:
      state = "EMPTY"
    draft = " (still the harness placeholder)" if d.drafted else ""
    lines.append(f"- {d.path} [{d.kind}] {state}, {d.size} bytes{draft}")
  return "\n".join(lines)


def draft_content(path: str) -> str | None:
  """A minimal placeholder for a text deliverable, or None for binary types."""
  base = posixpath.basename(path)
  ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
  note = "Draft placeholder written by the harness; to be completed."
  if ext in ("py", "yaml", "yml", "sh"):
    return f"# {note}\n"
  if ext == "html":
    return f"<!doctype html><html><body><p>{note}</p></body></html>\n"
  if ext == "xml":
    return f'<?xml version="1.0"?>\n<!-- {note} -->\n'
  if ext == "json":
    return json.dumps({"status": "draft", "note": note}) + "\n"
  if ext in ("md", "txt", "csv", "log"):
    return f"{note}\n"
  return None


"""Filtered MCP client for the task's MCP servers.

Some tasks expose catalogs of hundreds of tools (over 500 KB of schemas).
Sending all of them would blow up the context, so the harness always offers
three small meta tools instead:

- mcp_search(query): ranked tool names with one-line descriptions
- mcp_describe(server, tool): the full input schema of one tool
- mcp_call(server, tool, arguments): runs the tool

When the whole catalog is small (under the schema budget), the top-ranked
tools are also exposed directly as native functions named mcp__<server>__<tool>.
"""

from __future__ import annotations

import json
import re
from typing import Any

import taskbridge

STOP = set(
    "the a an and or of to in on for with by is are be this that it as at from"
    " your you all any each into file files task".split()
)


def _tokens(text: str) -> set[str]:
  return {
      t
      for t in re.findall(r"[a-z0-9]+", text.lower())
      if len(t) > 2 and t not in STOP
  }


def _safe(name: str) -> str:
  return re.sub(r"[^a-zA-Z0-9_-]", "_", name)[:40]


class ToolCatalog:
  def __init__(self, session: Any, schema_budget_chars: int, log=None):
    self.session = session
    self.schema_budget = schema_budget_chars
    self.log = log
    self.clients: dict[str, taskbridge.MCPClient] = {}
    self.tools: list[dict[str, Any]] = []  # each with "server"
    self.direct: dict[str, tuple[str, str]] = {}  # fn name -> (server, tool)
    self.catalog_chars = 0
    self.errors: list[str] = []

  async def connect(self) -> None:
    for server in self.session.mcp_servers:
      name, url = str(server.get("name") or ""), str(server.get("url") or "")
      if not name or not url:
        continue
      client = taskbridge.MCPClient(self.session, url, client="ple-harness")
      try:
        await client.initialize()
        tools = await client.list_tools()
      except taskbridge.Cancelled:
        raise
      except Exception as exc:  # a broken server must not end the task
        self.errors.append(f"{name}: {type(exc).__name__}: {exc}"[:300])
        continue
      self.clients[name] = client
      for t in tools:
        self.tools.append({**t, "server": name})
    self.catalog_chars = len(json.dumps(self.tools))
    self._choose_direct()

  def rank(self, query: str) -> list[dict[str, Any]]:
    q = _tokens(query)
    scored = []
    for i, t in enumerate(self.tools):
      words = _tokens(t["name"].replace("_", " ").replace("-", " "))
      desc = _tokens(t.get("description", "")[:600])
      score = 3 * len(q & words) + len(q & desc)
      scored.append((-score, i, t))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [t for _, _, t in scored]

  def _choose_direct(self) -> None:
    if not self.tools or self.catalog_chars > self.schema_budget:
      return
    for t in self.tools:
      fn = f"mcp__{_safe(t['server'])}__{_safe(t['name'])}"[:64]
      self.direct[fn] = (t["server"], t["name"])

  def summary(self) -> str:
    if not self.session.mcp_servers:
      return "This task has no MCP servers."
    lines = [
        f"MCP servers: {', '.join(self.clients) or 'none reachable'};"
        f" {len(self.tools)} tools, catalog {self.catalog_chars} chars."
    ]
    if self.errors:
      lines.append("MCP connection errors: " + "; ".join(self.errors))
    if self.tools and not self.direct:
      lines.append(
          "The catalog is large, so tools are reached through mcp_search,"
          " mcp_describe and mcp_call."
      )
    names = [f"{t['server']}.{t['name']}" for t in self.tools[:60]]
    if names:
      lines.append("Tool names: " + ", ".join(names) + (" ..." if len(self.tools) > 60 else ""))
    return "\n".join(lines)

  def function_defs(self) -> list[dict[str, Any]]:
    if not self.clients:
      return []
    defs = [
        _fn(
            "mcp_search",
            "Search the task's MCP tools by keywords. Returns the best matches"
            " with server, tool name and a short description.",
            {"query": {"type": "string"}},
            ["query"],
        ),
        _fn(
            "mcp_describe",
            "Show the full input schema of one MCP tool.",
            {"server": {"type": "string"}, "tool": {"type": "string"}},
            ["tool"],
        ),
        _fn(
            "mcp_call",
            "Call one MCP tool on a task MCP server and return its result.",
            {
                "server": {"type": "string"},
                "tool": {"type": "string"},
                "arguments": {"type": "object"},
            },
            ["tool"],
        ),
    ]
    for fn, (server, tool) in self.direct.items():
      t = next(x for x in self.tools if x["server"] == server and x["name"] == tool)
      schema = t.get("inputSchema") or {"type": "object", "properties": {}}
      defs.append({
          "type": "function",
          "function": {
              "name": fn,
              "description": (f"[MCP {server}] " + t.get("description", ""))[:1000],
              "parameters": schema if schema.get("type") == "object" else {"type": "object", "properties": {}},
          },
      })
    return defs

  def _find(self, server: str | None, tool: str) -> dict[str, Any] | None:
    # Models sometimes pass "server.tool" or "server/tool" as the tool name.
    if tool and not any(t["name"] == tool for t in self.tools):
      for sep in (".", "/", "__"):
        if sep in tool:
          head, tail = tool.split(sep, 1)
          if head in self.clients and any(t["name"] == tail for t in self.tools):
            server, tool = head, tail
            break
    for t in self.tools:
      if t["name"] == tool and (not server or t["server"] == server):
        return t
    for t in self.tools:  # case-insensitive fallback
      if t["name"].lower() == tool.lower() and (not server or t["server"] == server):
        return t
    return None

  async def dispatch(self, name: str, args: dict[str, Any]) -> str | None:
    """Handles an MCP meta or direct tool. Returns None if not an MCP tool."""
    if name in self.direct:
      server, tool = self.direct[name]
      return await self._call(server, tool, args)
    if name == "mcp_search":
      ranked = self.rank(str(args.get("query", "")))[:15]
      if not ranked:
        return "No MCP tools are available."
      return "\n".join(
          f"- {t['server']}.{t['name']}: {t.get('description', '').strip().splitlines()[0][:200] if t.get('description', '').strip() else ''}"
          for t in ranked
      )
    if name == "mcp_describe":
      t = self._find(args.get("server"), str(args.get("tool", "")))
      if not t:
        return f"No MCP tool named {args.get('tool')!r}. Use mcp_search."
      return json.dumps({
          "server": t["server"],
          "name": t["name"],
          "description": t.get("description", "")[:4000],
          "inputSchema": t.get("inputSchema"),
      })[:12000]
    if name == "mcp_call":
      arguments = args.get("arguments") or {}
      if isinstance(arguments, str):
        try:
          arguments = json.loads(arguments)
        except ValueError:
          return "arguments must be a JSON object"
      return await self._call(args.get("server"), str(args.get("tool", "")), arguments)
    return None

  async def _call(self, server: str | None, tool: str, arguments: Any) -> str:
    t = self._find(server, tool)
    if not t:
      return f"No MCP tool named {tool!r} on server {server!r}. Use mcp_search."
    client = self.clients.get(t["server"])
    if client is None:
      return f"MCP server {t['server']} is not connected."
    if not isinstance(arguments, dict):
      return "arguments must be a JSON object"
    try:
      result = await client.call_tool(t["name"], arguments)
    except taskbridge.Cancelled:
      raise
    except Exception as exc:
      return f"MCP call failed: {type(exc).__name__}: {exc}"[:2000]
    parts = []
    for block in result.get("content") or []:
      if isinstance(block, dict):
        if block.get("type") == "text":
          parts.append(str(block.get("text", "")))
        else:
          parts.append(json.dumps({k: v for k, v in block.items() if k != "data"})[:500])
    if result.get("structuredContent") is not None and not parts:
      parts.append(json.dumps(result["structuredContent"]))
    text = "\n".join(parts) or json.dumps(result)[:4000]
    if result.get("isError"):
      text = "MCP tool reported an error:\n" + text
    return text


def _fn(name: str, description: str, props: dict[str, Any], required: list[str]) -> dict[str, Any]:
  return {
      "type": "function",
      "function": {
          "name": name,
          "description": description,
          "parameters": {"type": "object", "properties": props, "required": required},
      },
  }

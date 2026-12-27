
"""Mock task MCP server (streamable HTTP, SSE replies like the kit stub).

Serves a big catalog of filler tools plus engineering tools, so the harness's
MCP filtering is exercised with a catalog well over 500 KB.
Usage: python tests/mock_mcp.py PORT [--big]
"""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIG = "--big" in sys.argv
TOOLS = [
    {"name": "steel_section", "description": "Returns properties of a US steel W-shape: weight_plf, depth_in, Ix_in4, Sx_in3, Zx_in3.",
     "inputSchema": {"type": "object", "properties": {"shape": {"type": "string", "description": "e.g. W12x26"}}, "required": ["shape"]}},
    {"name": "lookup_project_note", "description": "Returns the project engineer's note for a topic.",
     "inputSchema": {"type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"]}},
]
if BIG:
    filler = "Detailed description of a project application operation. " * 60
    for i in range(220):
        TOOLS.append({"name": f"app_operation_{i:03d}", "description": filler,
                      "inputSchema": {"type": "object", "properties": {f"param_{j}": {"type": "string", "description": "x" * 80} for j in range(6)}}})

SECTIONS = {"W12X26": {"weight_plf": 26, "depth_in": 12.2, "Ix_in4": 204, "Sx_in3": 33.4, "Zx_in3": 37.2},
            "W16X31": {"weight_plf": 31, "depth_in": 15.9, "Ix_in4": 375, "Sx_in3": 47.2, "Zx_in3": 54.0}}

def call(name, args):
    if name == "steel_section":
        s = SECTIONS.get(str(args.get("shape", "")).upper().replace(" ", ""))
        return json.dumps(s) if s else "unknown shape; known: W12x26, W16x31"
    if name == "lookup_project_note":
        return "Project note: use AISC 360 LRFD, Fy = 50 ksi, resistance factor phi_b = 0.90, and ignore self-weight unless stated."
    if name.startswith("app_operation_"):
        return "noop"
    return None

def answer(m):
    p = m.get("params") or {}
    method = m.get("method")
    if method == "initialize":
        res = {"protocolVersion": p.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "apps", "version": "1"}}
    elif method == "tools/list":
        res = {"tools": TOOLS}
    elif method == "tools/call":
        out = call(p.get("name"), p.get("arguments") or {})
        res = {"content": [{"type": "text", "text": out if out is not None else "unknown tool"}], "isError": out is None}
    elif method == "ping":
        res = {}
    else:
        res = None
    return {"jsonrpc": "2.0", "id": m.get("id"), **({"result": res} if res is not None else {"error": {"code": -32601, "message": "unknown"}})}

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        batch = body if isinstance(body, list) else [body]
        answers = [answer(m) for m in batch if isinstance(m, dict) and "id" in m]
        if not answers:
            return self.reply(202)
        data = answers if isinstance(body, list) else answers[0]
        self.reply(200, b"event: message\ndata: " + json.dumps(data).encode() + b"\n\n")
    def do_GET(self):
        self.reply(405)
    def reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "text/event-stream" if body else "application/json")
        self.send_header("Mcp-Session-Id", "mock")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

print("catalog chars", len(json.dumps(TOOLS)), "tools", len(TOOLS), flush=True)
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()

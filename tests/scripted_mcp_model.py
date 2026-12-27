
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
STATE = {"n": 0}
def tc(name, args):
    return "", [{"id": f"c{time.time_ns()}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]
def decide(messages):
    system = messages[0].get("content") or ""
    tools_done = any(m.get("role") == "tool" for m in messages)
    if "planning engineer" in system:
        return ("Plan: call lookup_project_note via mcp_call, write /app/mcp.txt", None)
    if "independent reviewer" in system:
        return ("PASS", None)
    STATE["n"] += 1
    if STATE["n"] == 1:
        return tc("mcp_search", {"query": "project note"})
    if STATE["n"] == 2:
        return tc("mcp_call", {"server": "apps", "tool": "lookup_project_note", "arguments": {"topic": "design"}})
    if STATE["n"] == 3:
        note = ""
        for m in messages:
            if m.get("role") == "tool" and "Project note" in str(m.get("content")):
                note = m["content"]
        return tc("write_file", {"path": "/app/mcp.txt", "content": note})
    return ("Wrote /app/mcp.txt with the project note.", None)
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        content, calls = decide(req["messages"])
        msg = {"role": "assistant", "content": content}
        if calls: msg["tool_calls"] = calls
        body = json.dumps({"choices": [{"message": msg, "finish_reason": "tool_calls" if calls else "stop"}], "usage": {"prompt_tokens": 100, "completion_tokens": 20}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()

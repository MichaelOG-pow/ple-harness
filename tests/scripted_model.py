
"""Scripted OpenAI-compatible model server for deterministic harness tests.

Chooses its reply from the role in the system prompt and what has happened so
far, and can emit either native tool_calls or text-protocol tool calls.
Streams SSE like llama-server. Usage: python tests/scripted_model.py PORT [--text]
"""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TEXT = "--text" in sys.argv
STATE = {"worker_writes": 0, "verify": 0, "slow": "--slow" in sys.argv}


def tc(name, args):
    return {"content": "", "tool_calls": [{"id": f"c{time.time_ns()}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}]}


def text_call(name, args):
    return {"content": "<tool_call>" + json.dumps({"name": name, "arguments": args}) + "</tool_call>"}


def call(name, args):
    return text_call(name, args) if TEXT else tc(name, args)


def decide(messages):
    system = messages[0].get("content") or ""
    if isinstance(system, list):
        system = " ".join(p.get("text", "") for p in system)
    convo = json.dumps(messages)
    if "planning engineer" in system:
        if not any(m.get("role") == "tool" for m in messages) and "Result of" not in convo:
            return call("bash", {"command": "ls -la /app"})
        return {"content": "Plan: write /app/output/answer.txt containing 42. Check with cat."}
    if "independent reviewer" in system:
        STATE["verify"] += 1
        if not any(m.get("role") == "tool" for m in messages) and "Result of" not in convo:
            return call("read_file", {"path": "/app/output/answer.txt"})
        if STATE["verify"] <= 2 and "41" in convo:
            return {"content": "1. /app/output/answer.txt contains 41 but must contain 42."}
        return {"content": "PASS"}
    # worker
    if STATE["slow"]:
        time.sleep(60)
    if STATE["worker_writes"] == 0:
        STATE["worker_writes"] = 1
        return call("write_file", {"path": "/app/output/answer.txt", "content": "41\n"})
    if "contains 41" in convo and STATE["worker_writes"] == 1:
        STATE["worker_writes"] = 2
        return call("write_file", {"path": "/app/output/answer.txt", "content": "42\n"})
    if "mcp" in convo.lower() and "MCP-RESULT" not in convo and "secret" in convo.lower() and STATE.get("mcp", 0) == 0:
        STATE["mcp"] = 1
        return call("mcp_call", {"tool": "secret_word", "arguments": {}})
    return {"content": "Wrote /app/output/answer.txt."}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": [{"id": "scripted"}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        if TEXT and req.get("tools"):
            self.send_response(400); self.end_headers(); self.wfile.write(b'{"error":"tools not supported"}'); return
        reply = decide(req["messages"])
        prompt_tokens = len(json.dumps(req["messages"])) // 4
        msg = {"role": "assistant", "content": reply.get("content", "")}
        finish = "stop"
        if reply.get("tool_calls"):
            msg["tool_calls"] = reply["tool_calls"]; finish = "tool_calls"
        out_tokens = len(json.dumps(msg)) // 4
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        # split content into two deltas to exercise stream assembly
        c = msg["content"]
        deltas = [{"role": "assistant", "content": c[: len(c) // 2]}, {"content": c[len(c) // 2 :]}]
        if msg.get("tool_calls"):
            t = msg["tool_calls"][0]
            a = t["function"]["arguments"]
            deltas.append({"tool_calls": [{"index": 0, "id": t["id"], "function": {"name": t["function"]["name"], "arguments": a[:3]}}]})
            deltas.append({"tool_calls": [{"index": 0, "function": {"arguments": a[3:]}}]})
        for d in deltas:
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": d, "finish_reason": None}]}).encode() + b"\n\n")
        self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": finish}],
                        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": out_tokens,
                                  "prompt_tokens_details": {"cached_tokens": prompt_tokens // 2}}}).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()

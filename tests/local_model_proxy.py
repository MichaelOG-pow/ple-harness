
"""Local stand-in for kit/model_proxy: forwards OpenAI-compatible requests from
the kit's serve container to a local llama-server, rewriting the model name.
Logs request/response bodies to /workspace/ple-harness-logs/proxy-bodies.log.
Usage: python tests/local_model_proxy.py [listen_port] [llama_port]
"""
import json, sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LISTEN = int(sys.argv[1]) if len(sys.argv) > 1 else 8098
TARGET = "http://127.0.0.1:" + (sys.argv[2] if len(sys.argv) > 2 else "8095")
LOG = "/workspace/ple-harness-logs/proxy-bodies.log"


def logline(kind, data):
    with open(LOG, "a") as f:
        f.write(kind + " " + data.decode("utf-8", "replace")[:60000].replace("\n", "\\n") + "\n")


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _forward(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        if body:
            logline("REQUEST", body)
            try:
                data = json.loads(body)
                if isinstance(data, dict) and "model" in data:
                    data["model"] = "local-model"
                    body = json.dumps(data).encode()
            except ValueError:
                pass
        req = urllib.request.Request(TARGET + self.path, data=body, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req, timeout=1800)
            status, payload = resp.status, resp.read()
            ctype = resp.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as e:
            status, payload, ctype = e.code, e.read(), "application/json"
        logline("RESPONSE", payload)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        self._forward("POST")

    def do_GET(self):
        self._forward("GET")

    def log_message(self, fmt, *args):
        sys.stderr.write("proxy: " + (fmt % args) + "\n")


ThreadingHTTPServer(("0.0.0.0", LISTEN), H).serve_forever()

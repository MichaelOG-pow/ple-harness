
"""Local stand-in for the PLE evaluator, for testing without Docker.

Connects to the harness WebSocket server as the evaluator does, sends a task
message, executes exec / read_file / write_file / http requests on this
machine, records log / usage / done / error, and can send cancel to test the
timeout handshake.

Usage:
  python tests/local_evaluator.py --port 8765 --task tests/tasks/beam.json --workdir /app
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

import websockets


class LocalEvaluator:
  def __init__(self, workdir: str, log_path: str | None = None):
    self.workdir = workdir
    self.events: list[dict] = []
    self.log_path = log_path
    self.done: dict | None = None
    self.started = time.monotonic()

  def record(self, msg: dict) -> None:
    msg = {**msg, "t": round(time.monotonic() - self.started, 2)}
    self.events.append(msg)
    if self.log_path:
      with open(self.log_path, "a") as f:
        f.write(json.dumps(msg)[:4000] + "\n")

  def path(self, p: str) -> str:
    return p if os.path.isabs(p) else os.path.join(self.workdir, p)

  async def handle(self, req: dict) -> dict:
    kind, rid = req.get("type"), req.get("id")
    try:
      if kind == "exec":
        timeout = min(int(req.get("timeout_sec") or 120), 600)
        proc = await asyncio.create_subprocess_exec(
            "bash", "-c", req["command"],
            cwd=self.workdir,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        timed_out = False
        try:
          out, _ = await asyncio.wait_for(proc.communicate(), timeout)
          code = proc.returncode
        except asyncio.TimeoutError:
          timed_out = True
          os.killpg(proc.pid, signal.SIGKILL)
          out, _ = await proc.communicate()
          code = 124
        text = out.decode("utf-8", "replace")
        truncated = len(text) > 100_000
        if truncated:
          text = text[:50_000] + "\n...\n" + text[-50_000:]
        return {"type": "result", "id": rid, "exit_code": code, "output": text,
                "truncated": truncated, "timed_out": timed_out}
      if kind == "read_file":
        p = self.path(req["path"])
        if not os.path.isfile(p):
          return {"type": "result", "id": rid, "ok": False, "error": f"not a file: {p}"}
        data = open(p, "rb").read()
        cut = data[:10_000_000]
        return {"type": "result", "id": rid, "ok": True,
                "content_b64": base64.b64encode(cut).decode(), "size": len(data),
                "truncated": len(cut) < len(data)}
      if kind == "write_file":
        p = self.path(req["path"])
        os.makedirs(os.path.dirname(p) or "/", exist_ok=True)
        data = base64.b64decode(req.get("content_b64") or "")
        with open(p, "ab" if req.get("append") else "wb") as f:
          f.write(data)
        return {"type": "result", "id": rid, "ok": True, "size": os.path.getsize(p)}
      if kind == "http":
        body = base64.b64decode(req.get("body_b64") or "")
        r = urllib.request.Request(
            req["url"], data=body if req.get("method", "POST") != "GET" else None,
            headers=req.get("headers") or {}, method=req.get("method") or "POST",
        )
        def do():
          try:
            with urllib.request.urlopen(r, timeout=int(req.get("timeout_sec") or 120)) as resp:
              return resp.status, dict(resp.headers), resp.read()
          except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()
        status, headers, data = await asyncio.to_thread(do)
        return {"type": "result", "id": rid, "ok": True, "status": status,
                "headers": headers, "body_b64": base64.b64encode(data).decode(),
                "truncated": False}
      return {"type": "result", "id": rid, "ok": False, "error": f"unknown request {kind}"}
    except Exception as exc:
      return {"type": "result", "id": rid, "ok": False, "error": f"{type(exc).__name__}: {exc}"}

  async def run(self, url: str, task: dict, cancel_after: float | None = None,
                timeout: float = 1800) -> dict:
    async with websockets.connect(url, max_size=16 * 2**20, ping_interval=None) as ws:
      await ws.send(json.dumps(task))
      pending: set[asyncio.Task] = set()
      lock = asyncio.Lock()

      async def serve_one(req):
        res = await self.handle(req)
        async with lock:
          await ws.send(json.dumps(res))

      async def canceller():
        await asyncio.sleep(cancel_after)
        async with lock:
          await ws.send(json.dumps({"type": "cancel", "reason": "timeout"}))
        self.record({"type": "cancel_sent"})

      cancel_task = asyncio.create_task(canceller()) if cancel_after else None
      deadline = time.monotonic() + timeout
      try:
        while True:
          left = deadline - time.monotonic()
          if cancel_after and any(e.get("type") == "cancel_sent" for e in self.events):
            left = min(left, 10.0)
          try:
            frame = await asyncio.wait_for(ws.recv(), max(0.1, left))
          except asyncio.TimeoutError:
            self.record({"type": "evaluator_timeout"})
            break
          except websockets.exceptions.ConnectionClosed:
            self.record({"type": "closed_without_done"} if self.done is None else {"type": "closed"})
            break
          msg = json.loads(frame)
          kind = msg.get("type")
          if kind in ("exec", "read_file", "write_file", "http"):
            self.record({"type": "request", "kind": kind,
                         "detail": str(msg.get("command") or msg.get("path") or msg.get("url"))[:300]})
            t = asyncio.create_task(serve_one(msg))
            pending.add(t)
            t.add_done_callback(pending.discard)
          else:
            self.record(msg)
            if kind in ("done", "error"):
              self.done = msg
              break
      finally:
        if cancel_task:
          cancel_task.cancel()
        for t in pending:
          t.cancel()
    return self.summary()

  def summary(self) -> dict:
    usage = [e for e in self.events if e.get("type") == "usage"]
    return {
        "done": self.done,
        "elapsed_sec": round(time.monotonic() - self.started, 1),
        "requests": sum(1 for e in self.events if e.get("type") == "request"),
        "usage_reports": len(usage),
        "input_tokens": sum(int(u.get("input_tokens") or 0) for u in usage),
        "output_tokens": sum(int(u.get("output_tokens") or 0) for u in usage),
        "cache_read_tokens": sum(int(u.get("cache_read_tokens") or 0) for u in usage),
        "logs": [e.get("text") for e in self.events if e.get("type") == "log"],
        "cancel_sent": any(e.get("type") == "cancel_sent" for e in self.events),
    }


def main() -> None:
  ap = argparse.ArgumentParser()
  ap.add_argument("--url", default="ws://127.0.0.1:8765")
  ap.add_argument("--task", required=True, help="JSON file with instruction, limits, mcp_servers")
  ap.add_argument("--workdir", default="/app")
  ap.add_argument("--cancel-after", type=float, default=None)
  ap.add_argument("--timeout", type=float, default=1800)
  ap.add_argument("--trace", default=None)
  ap.add_argument("--out", default=None)
  args = ap.parse_args()
  spec = json.load(open(args.task))
  task = {
      "type": "task",
      "protocol": 1,
      "session": "local-test",
      "instruction": spec["instruction"],
      "workdir": spec.get("workdir", args.workdir),
      "limits": spec.get("limits", {"agent_timeout_sec": 1200, "exec_timeout_sec": 600,
                                    "max_output_bytes": 100000, "max_write_bytes": 10000000}),
      "mcp_servers": spec.get("mcp_servers", []),
  }
  ev = LocalEvaluator(task["workdir"], args.trace)
  result = asyncio.run(ev.run(args.url, task, args.cancel_after, args.timeout))
  text = json.dumps(result, indent=2)
  if args.out:
    open(args.out, "w").write(text)
  print(text)


if __name__ == "__main__":
  main()

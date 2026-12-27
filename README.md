
# ple-plan-verify-tracker

An entry for [Google - Agent Harness on Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam).
It is a plan, work, and fresh-context verify harness with a deliverable tracker. It talks to any OpenAI-compatible chat endpoint, including the Google-sponsored gateway and a local llama-server.

submission.yaml declares model_api: google-cloud/gemini-4-neon for Stage 2. License: MIT (see LICENSE). taskbridge.py is the competition kit's protocol implementation (Apache-2.0, Google LLC), copied unmodified.

## Architecture

```
evaluator  <--WebSocket protocol-->  serve.py -> harness.solve
                                          |
   1. Intake      parse deliverable paths from the instruction, inventory the workspace,
                  connect to task MCP servers, write placeholders for missing text outputs
   2. Plan        read-only planner writes a checklist (deliverables, inputs, method, checks)
   3. Work        worker uses bash / read_file / write_file / list_files / check_deliverables
                  and MCP tools; nudges it if it stops while tracked deliverables are missing
   4. Verify      deterministic checks (existence, size, JSON/CSV/Python/Office/PDF validity,
                  leftover placeholders) + fresh-context reviewer; up to 2 repair rounds
   5. Done        summary + deliverable status; kept current so cancel/timeout still sends done
```

Files:

| File | Purpose |
|---|---|
| submission.yaml | model, install and serve commands |
| serve.py | WebSocket entrypoint |
| harness.py | phase loop, budgets, compaction, summaries |
| ple_config.py | environment config, local override, price table |
| ple_intake.py | deliverable parsing, inventory, tracker, placeholders |
| ple_mcp.py | MCP client with tool filtering (mcp_search / mcp_describe / mcp_call for large catalogs) |
| ple_model.py | streaming OpenAI-compatible client, retries, Claude cache markers, text tool fallback |
| ple_tools.py | container tools, deterministic checks, text tool protocol, path retargeting |
| taskbridge.py | competition protocol (from the kit) |
| tests/ | offline tests, local evaluator, mock MCP server, scripted models, local model proxy |

Environment knobs (all optional): PLE_LOCAL_MODEL_URL, PLE_LOCAL_MODEL_NAME, PLE_LOCAL_MODEL_KEY, PLE_CONTEXT_TOKENS, PLE_COMPACT_AT_TOKENS, PLE_MAX_TOTAL_TOKENS (default 90,000,000), PLE_MAX_OUTPUT_TOKENS, PLE_REASONING_EFFORT, PLE_TOOL_MODE (auto/native/text), PLE_MAX_FIX_ROUNDS, PLE_RESULT_CHARS, PLE_MCP_SCHEMA_BUDGET_CHARS, PLE_RESERVE_SEC.

## Local development without a paid key

```bash
# llama-server on port 8095, OpenAI-compatible
PORT=8771 PLE_LOCAL_MODEL_URL=http://127.0.0.1:8095/v1 PLE_LOCAL_MODEL_NAME=local python serve.py &
python tests/local_evaluator.py --url ws://127.0.0.1:8771 --task tests/tasks/smoke.json
uv run --group dev pytest -q
```

With the competition kit (needs Docker), route the declared google-cloud model to a local server:

```bash
python tests/local_model_proxy.py 8098 8095 &    # rewrites the model name for llama-server
MODEL_PROXY_URL=http://localhost:8098 MODEL_PROXY_KEY=local uv run python -m kit check ../ple-harness --cancel-test
```

## Dev set (after Hugging Face access)

```bash
uv run python eval/run.py ../ple-harness          # writes ../ple-harness/artifacts/
uv run python -m kit artifacts ../ple-harness
```

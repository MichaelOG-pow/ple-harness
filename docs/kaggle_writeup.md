# ple-plan-verify-tracker: Deterministic Guardrails and Fresh-Context Verification for Physical Engineering

**Repository:** https://github.com/MichaelOG-pow/ple-harness
**Commit SHA:** `<PASTE_40_CHAR_COMMIT_SHA_FROM_FINAL_PUSH>`
**Stage 2 Target Model (`submission.yaml`):** `google-cloud/gemini-4-neon`
**Local Dev Artifacts Model & Judge:** `gemini-3.5-flash-lite` via local OpenAI-compatible proxy (`http://localhost:8098`); local judge routed through the same proxy (organizers re-score `artifacts/` with the official Stage 2 judge).

---

## Executive Summary & Main Finding

Long-horizon physical engineering tasks fail less often from missing physics formulas than from **silent contract, schema, and context-management failures**. Across 16 evaluated public dev tasks in Physical-Engineering's Last Exam (PLE), moving from our earlier harness version to **`ple-plan-verify-tracker`**—a four-phase harness combining deliverable tracking, JSON-safe context compaction, deterministic format/schema validation, and fresh-context verification—raised non-zero task completion from **6/14 to 11/16** and added five new non-zero tasks: `heat-rejection-life-cycle-cost` (**0.0 -> 0.1214**), `foundation-strategy` (**0.1125**), `mv-conveyance-study` (**0.0 -> 0.0712**), `cooling-water-flush-plan` (**0.0 -> 0.0694**), and `eor-review-corrections` (**0.0 -> 0.0349**), alongside top scores of **0.1815** (`seismic-diaphragm-shear`), **0.1768** (`frame-extension-method`), **0.1584** (`lv-cable-sizing`), and **0.1391** (`data-hall-device-takeoff`).

Our central empirical finding is **register forfeiture**: across Electrical, Structural, and Mechanical tasks, an agent can compute the right engineering physics (e.g., turbulent Reynolds numbers and pump duty points in `cooling-water-flush-plan`) yet lose credit for entire constraint families because it omitted the corresponding requirement IDs in the deliverable's constraint register. Paired with strict IFC4 EXPRESS schema gates and guide-specification length/fidelity gates, deterministic pre-submission checks are the highest-leverage lever in an engineering harness.

![Architecture Diagram](figures/fig1_architecture.png)

---

## 1. System Architecture

`ple-plan-verify-tracker` runs as a lightweight Python WebSocket server (`serve.py`, `harness.py`, `ple_intake.py`, `ple_tools.py`, `ple_mcp.py`, `ple_model.py`) over the official `taskbridge.py` protocol with zero external runtime dependencies beyond standard libraries and HTTP/WebSocket clients. Every task executes four budgeted phases:

1. **Intake & Catalog Filtering (`ple_intake.py`, `ple_mcp.py`):** Parses required output paths from the prompt while explicitly distinguishing input templates and bare archive members from top-level deliverables. Connects to local MCP servers (documents, spreadsheets, CAD, email); when the tool schema exceeds a character budget, it exposes compact `mcp_search` / `mcp_describe` / `mcp_call` meta-tools instead of flooding the context window. Writes safe draft placeholders only for missing text outputs so a hard timeout never leaves an expected path absent.
2. **Read-Only Planner (12% time share, <= 14 turns):** Inspects drawings, spreadsheets, PDFs, and schemas without modifying files. Outputs a structured checklist of exact deliverable paths, archive members, guide specifications to edit in place, required register IDs, and programmatic self-checks.
3. **Worker Engineer (up to 80 turns, wraps at 30% time remaining):** Executes calculations in Python, edits templates in place, and retargets misplaced writes to tracked deliverable paths. Uses **JSON-safe context compaction** (`_compact_tool_args` + `_sanitize_tool_pairs`) that shrinks old tool arguments without corrupting JSON syntax or breaking assistant/tool-reply pairs, preserving model thought signatures and recovering from HTTP 400 errors via a clean history-reset fallback.
4. **Deterministic Check + Fresh-Context Verifier & Repair (up to 2 repair rounds):** Runs `CHECK_SCRIPT` inside the task container to validate JSON/CSV/PDF/ZIP integrity, IFC STEP relationship syntax and `ifcopenshell.validate` EXPRESS rules, `solution.py` execution, `.docx` word counts (flagging <400-word stubs), and `.xlsx` sheet/row counts. A fresh-context verifier sees only the instruction, plan, and worker summary—never the worker's rationalizations—and returns either `PASS` or a numbered list of concrete gaps for targeted repair.

---

## 2. Insight & Failure Analysis (Real Failures & Ablations)

Inspecting grader verifier outputs (`paper_score.json`, `client_metrics.json`, `artifacts.json`, `grade.json`) exposed five concrete failure modes and guided targeted, general fixes:

| Iteration / Change | Affected Tasks | Observed Failure Before Fix | Result After Fix |
|---|---|---|---|
| **JSON-safe compaction + 400 reset** (`ba36660`) | `eor-review-corrections`, `mv-conveyance-study` | Naive string slicing truncated `tool_calls` JSON mid-task, causing repeated HTTP 400 crashes and `0.0` scores | `eor-review-corrections` **0.0 -> 0.0349**; `mv-conveyance-study` **0.0 -> 0.0712** |
| **Intake template filter** (`ba36660`) | `cooling-water-flush-plan`, `heat-rejection-life-cycle-cost`, `foundation-strategy` | `ple_intake` mistook input schema/template paths for missing outputs and overwrote them with draft placeholders | `cooling-water-flush-plan` **0.0 -> 0.0694**; `heat-rejection-life-cycle-cost` **0.0 -> 0.1214**; `foundation-strategy` **0.1125** |
| **IFC STEP + EXPRESS validator** (`8be036e`) | `data-center-site-model`, `data-hall-mep-routing`, `data-hall-mep-routing-offset` | Bare integers in `IFCRELAGGREGATES(..., (46))` triggered grader `AttributeError`; 3D `TrueNorth` and invalid `IfcShapeRepresentationTypes` failed `ERR_VALIDATE` | Deterministic `CHECK_SCRIPT` now catches bare integers (single & multi) and runs `ifcopenshell.validate` on `.ifc` and `solution.py` outputs (reruns queued) |
| **DOCX word-count & XLSX row audit** (`8be036e`) | `division-26-specifications`, register-heavy tasks | Agent wrote short 1–6% length `.docx` summaries instead of editing the provided PDF UFGS guide specs (fidelity 0.003–0.022); omitted register IDs forfeited passing physics checks | `CHECK_SCRIPT` flags <400-word `.docx` files inside `.zip` archives and reports per-sheet `.xlsx` row counts; prompts mandate full-text PDF guide extraction (rerun queued) |

**Ideas that did not work:**
- *Prompt-only reminders for template fidelity:* Adding a prompt rule to "copy and edit templates in place" did not stop `gemini-3.5-flash-lite` from writing short `.docx` summaries on `division-26-specifications` when the guide specs were provided as PDFs. Moving the check into deterministic `CHECK_SCRIPT` output (word count + explicit warning) is required to force repair.
- *Naive character-based context truncation:* Clipping old tool-call arguments by raw character offset broke JSON escaping and orphaned tool replies, causing unrecoverable HTTP 400 loops on 100+ step tasks.

![Failure Breakdown](figures/fig3_failure_breakdown.png)

---

## 3. Engineering Reasoning: Agent vs. Licensed Engineer (`cooling-water-flush-plan`)

To compare our agent against a licensed mechanical engineer, we analyzed `cooling-water-flush-plan` (score **0.0694** on `8be036e`, up from **0.0**). A licensed engineer preparing a data-center condenser/chilled-water flushing program works in three disciplined layers:

1. **Hydraulic & physical sizing:** For each circuit (e.g., `C3`), compute pipe internal volume from isometric lengths and diameters, select flushing velocity >= 4.0 fps to guarantee turbulent scour (`Re > 4000`), and match temporary skid pump curves to system head loss. **Where the agent succeeded:** On circuit `C3`, the grader confirmed `H01_flush_velocity: true` (4.00 fps floor met), `H02_flow_regime: true` (turbulent in every leg, declared Reynolds number agreed), `H03_skid_capability: true` (valid duty point per stage), `H16_temporary_power: true`, and `H18_pressure_and_test: true`.
2. **Mass-balance & chemical closure:** Multiply exact circuit volume by cleaner/passivator concentration, rinse cycles, and municipal discharge caps. **Where the agent diverged:** It declared a flush volume of 516.9 gal vs. 6,203 gal true system volume (`H04_circuit_volume: false`), cascading into under-dosed chemistry (`H07`, `H11`) and schedule errors (`H20`). A licensed engineer cross-checks total system volume against nominal pipe-length × gal/ft tables before sizing chemical totes.
3. **Traceable requirement register:** In real EPC submittals, every design basis requirement (`R03`, `R09`, `R15`…) must be logged and closed out in the submittal register. Even though the agent satisfied `H02_flow_regime`, omitting `R03`/`R09`/`R15`/`R16`/`R17`/`R21`/`R32` caused the grader to forfeit credit for seven constraint families. This mirrors real engineering QA: unlogged compliance is treated as non-compliance.

---

## 4. Efficiency, Scaling & Cross-Model Generalizability

![Score vs Cost](figures/fig2_score_vs_cost.png)

Plotting dev score against total token budget on `gemini-3.5-flash-lite` reveals two clear regimes:
- **Sub-2.5M tokens (~$0.15–$0.20 at flash-lite reference rates):** Tasks that produce schema-valid deliverables quickly (`seismic-diaphragm-shear` at **0.83M tokens -> 0.1815**; `frame-extension-method` at **2.39M tokens -> 0.1768**) achieve our highest score-per-dollar. Conversely, tasks that exit early with IFC schema errors (`data-center-site-model`, `data-hall-mep-routing*`) or hit daily API quota (`fire-test-validation-memo`) spend 0.3–1.3M tokens for `0.0`.
- **Diminishing returns beyond ~4M tokens:** Cumulative mean score across the 16 evaluated tasks rises steadily up to ~4–5M tokens (`foundation-strategy` 3.2M -> 0.1125, `heat-rejection-life-cycle-cost` 3.3M -> 0.1214, `lv-cable-sizing` 4.0M -> 0.1584, `data-hall-device-takeoff` 5.2M -> 0.1391), after which extra worker turns mostly recycle context without fixing structural omissions unless a deterministic check flags the exact defect.

**Cross-Model Generalizability:** `ple-plan-verify-tracker` is model-agnostic by design: `ple_model.py` supports both native OpenAI-compatible function calling and a text `<tool_call>` fallback (`parse_text_calls`, verified by parameterized end-to-end unit tests in both modes), preserves Google `thought_signature` fields across compaction, and reads `MODEL_BASE_URL` / `MODEL_API_KEY` / `MODEL_NAME` solely from the runtime environment.

| Model Configuration | Family | Role in Evaluation | Observed Behavior / Target |
|---|---|---|---|
| `gemini-3.5-flash-lite` (local proxy) | Google Gemini | 16 dev tasks evaluated locally | 11/16 non-zero; peak **0.1815**; strong on structural/civil/electrical/mechanical calcs, sensitive to IFC EXPRESS & register omissions |
| `google-cloud/gemini-4-neon` (Stage 2 target) | Google Gemini 4 | Configured in `submission.yaml` | Not yet evaluated locally; same harness and validators, no model-specific code |
| Scripted OpenAI-compat / Text-protocol model | Agnostic (test suite) | CI unit & e2e protocol tests | 15/15 unit tests passing across native tool-call and text-protocol modes |

*(Note: Due to local free-tier API rate limits—daily quota 429s hit during `fire-test-validation-memo`—13 of the 29 dev tasks plus the quota-interrupted `fire-test-validation-memo` and 4 pre-`8be036e` zero-score tasks are queued for background completion before final deadline lock.)*

---

## 5. Reproducibility & Submission Verification

- **Open-Source License:** Apache-2.0 (`LICENSE` at repository root).
- **Automated Checks:** Verified with `uv run python -m kit check` and `uv run python -m kit artifacts` against the committed harness and `artifacts/` directory, plus `pytest` (15 unit tests covering intake filtering, JSON-safe compaction, MCP catalog ranking, IFC bare-integer detection, and short-`.docx` stub warnings).
- **No Hard-Coding:** Every fix is domain-general (STEP reference syntax, `ifcopenshell.validate`, ZIP/DOCX/XLSX structural checks, and JSON-safe compaction) and applies directly to the 56 hidden Stage 2 test tasks.

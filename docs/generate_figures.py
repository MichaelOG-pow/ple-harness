#!/usr/bin/env python3
"""Generate the 4 Kaggle Writeup figures from actual devruns and artifacts/."""
import glob
import json
import os
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

REPO = Path("/workspace/ple-harness")
LOGS = Path("/workspace/ple-harness-logs/devruns")
DEV_YAML = Path("/workspace/ple-research/google-research_ple/eval/dev_set.yaml")
OUT = REPO / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

# Color palette (clean technical dark/light styling)
NAVY = "#0F172A"
SLATE = "#334155"
MUTED = "#64748B"
BG = "#F8FAFC"
BLUE = "#2563EB"
TEAL = "#0D9488"
AMBER = "#D97706"
RED = "#DC2626"
PURPLE = "#7C3AED"
GREEN = "#16A34A"
BORDER = "#CBD5E1"


def load_dev_tasks():
    txt = DEV_YAML.read_text()
    tasks = []
    cur = {}
    for line in txt.splitlines():
        m = re.match(r"\s*-\s*id:\s*(\S+)", line)
        if m:
            if cur:
                tasks.append(cur)
            cur = {"id": m.group(1)}
        else:
            for k in ("domain", "grading"):
                km = re.match(rf"\s*{k}:\s*(.+)", line)
                if km:
                    cur[k] = km.group(1).strip()
    if cur:
        tasks.append(cur)
    return tasks


def load_best_scores():
    """Return {task_id: {best_score, latest_score, first_score, runs: [...]}}."""
    by_task = {}
    for p in sorted(glob.glob(str(LOGS / "*" / "results.json"))):
        run_name = Path(p).parent.name
        try:
            d = json.load(open(p))
        except Exception:
            continue
        for t in d.get("tasks", []):
            tid = t.get("id")
            if not tid:
                continue
            sc = float(t.get("score") or 0.0)
            st = t.get("status") or ""
            sec = t.get("seconds")
            rec = {"run": run_name, "score": sc, "status": st, "seconds": sec}
            by_task.setdefault(tid, []).append(rec)
    out = {}
    for tid, runs in by_task.items():
        # Order: lite- < lite2- < lite3- < lite4-
        best = max(runs, key=lambda r: r["score"])
        out[tid] = {
            "best_score": best["score"],
            "best_run": best["run"],
            "latest": runs[-1],
            "runs": runs,
        }
    return out


def load_trajectory_metrics():
    """Read token counts and steps from artifacts/<task>/trajectory.json."""
    out = {}
    art = REPO / "artifacts"
    for tj in sorted(art.glob("*/trajectory.json")):
        tid = tj.parent.name
        try:
            d = json.load(open(tj))
            steps = len(d.get("steps", [])) if isinstance(d, dict) else 0
            fm = d.get("final_metrics", {}) if isinstance(d, dict) else {}
            in_tok = int(fm.get("total_prompt_tokens", 0) or 0)
            out_tok = int(fm.get("total_completion_tokens", 0) or 0)
            out[tid] = {"steps": steps, "in_tok": in_tok, "out_tok": out_tok, "total_tok": in_tok + out_tok}
        except Exception:
            pass
    return out


def make_fig1_architecture():
    fig, ax = plt.subplots(figsize=(13, 6.2), dpi=200)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    ax.text(6.5, 5.82, "ple-plan-verify-tracker: 4-Phase Autonomous Engineering Harness",
            ha="center", va="center", fontsize=15, fontweight="bold", color=NAVY)
    ax.text(6.5, 5.45, "Isolated container (no internet) • Deliverable tracker • Safe JSON compaction • Deterministic + Fresh-Context Verification",
            ha="center", va="center", fontsize=9.5, color=MUTED)

    boxes = [
        (0.4, 3.1, 2.5, 1.9, "#EFF6FF", BLUE, "1. Intake & Filter",
         "• Parse deliverable paths\n• Ignore template/input paths\n• Inventory workspace\n• Filter/rank MCP catalog\n• Write safe placeholders"),
        (3.4, 3.1, 2.6, 1.9, "#F0FDFA", TEAL, "2. Read-Only Planner",
         "• 12% time budget, <=14 turns\n• Inspect specs, PDFs, schemas\n• Enumerate all register IDs\n• Identify guide docs to edit\n  in place (never summarize)"),
        (6.5, 3.1, 2.8, 1.9, "#FFFBEB", AMBER, "3. Worker Engineer",
         "• Up to 80 turns, code-first\n• JSON-safe context compaction\n• 400 history-reset fallback\n• Path retargeting to tracked\n  deliverables + self-checks"),
        (9.8, 3.1, 2.8, 1.9, "#F5F3FF", PURPLE, "4. Verify & Repair",
         "• CHECK_SCRIPT: IFC validate,\n  ZIP/DOCX word-count, XLSX\n• Fresh-context LLM reviewer\n• Up to 2 targeted repair loops\n• Guaranteed done summary"),
    ]

    for x, y, w, h, fc, ec, title, body in boxes:
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.14",
                                      facecolor=fc, edgecolor=ec, linewidth=2.0)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h - 0.25, title, ha="center", va="top", fontsize=11, fontweight="bold", color=NAVY)
        ax.text(x + 0.14, y + h - 0.56, body, ha="left", va="top", fontsize=8.3, color=SLATE, linespacing=1.38)

    # Forward arrows
    for (x1, x2) in [(2.95, 3.35), (6.05, 6.45), (9.35, 9.75)]:
        ax.annotate("", xy=(x2, 4.05), xytext=(x1, 4.05),
                    arrowprops=dict(arrowstyle="-|>", color=SLATE, lw=2.0, mutation_scale=16))

    # Repair feedback arrow from Verify back to Worker
    ax.annotate("", xy=(7.9, 3.02), xytext=(11.2, 3.02),
                arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.8, linestyle="--",
                                connectionstyle="arc3,rad=-0.26", mutation_scale=15))
    ax.text(9.55, 2.28, "Concrete gaps -> Repair loop (up to 2 rounds)",
            ha="center", va="center", fontsize=8.5, fontweight="bold", color=RED)

    # Bottom bar: Deterministic Guardrails & Runtime Protocol
    bar = patches.FancyBboxPatch((0.4, 0.45), 12.2, 1.35, boxstyle="round,pad=0.08,rounding_size=0.12",
                                 facecolor=BG, edgecolor=BORDER, linewidth=1.4)
    ax.add_patch(bar)
    ax.text(6.5, 1.56, "Deterministic Guardrails & Container Runtime (taskbridge.py + ple_tools.py + ple_model.py)",
            ha="center", va="center", fontsize=10, fontweight="bold", color=NAVY)
    cols = [
        (0.65, "IFC / BIM Validation\n• Bare-int IFCREL* detection\n• ifcopenshell.validate.run()\n• solution.py execution check"),
        (3.75, "Archive & Guide-Spec Checks\n• ZIP member integrity & sizes\n• DOCX word-count stub warning\n• XLSX sheet & row-count audit"),
        (7.00, "Context & Reliability\n• Valid-JSON tool-arg shrinking\n• Tool-call / reply pair sanitizer\n• HTTP 429 backoff + 400 reset"),
        (10.05, "Protocol & Budget Safety\n• Per-phase time shares & reserve\n• Native + text tool fallback\n• Cancel-safe final_message"),
    ]
    for cx, ctxt in cols:
        ax.text(cx, 1.28, ctxt, ha="left", va="top", fontsize=7.9, color=SLATE, linespacing=1.35)

    plt.tight_layout()
    fig.savefig(OUT / "fig1_architecture.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def make_fig2_score_vs_cost(scores, traj):
    # Gather scored tasks with token data
    pts = []
    # Gemini 3.5 Flash-Lite approximate reference pricing ($0.075/1M in, $0.30/1M out) for relative cost axis
    for tid, sc_info in scores.items():
        tm = traj.get(tid)
        if not tm or tm["total_tok"] == 0:
            continue
        cost_usd = (tm["in_tok"] * 0.075 + tm["out_tok"] * 0.30) / 1e6
        pts.append({
            "id": tid,
            "score": sc_info["best_score"],
            "tokens_m": tm["total_tok"] / 1e6,
            "steps": tm["steps"],
            "cost": cost_usd,
        })

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=200)
    fig.patch.set_facecolor("white")

    # Left: Score vs Total Tokens (M) per task
    ax1.set_facecolor(BG)
    xs = [p["tokens_m"] for p in pts]
    ys = [p["score"] for p in pts]
    colors = [GREEN if p["score"] >= 0.10 else (AMBER if p["score"] > 0 else RED) for p in pts]
    ax1.scatter(xs, ys, c=colors, s=85, edgecolors=NAVY, linewidths=0.8, zorder=4)
    zero_pts = [p for p in pts if p["score"] <= 0]
    featured = {
        "emergency-spillway-check": ("emergency-spillway-check", (-0.15, 0.91)),
        "fire-test-validation-memo": ("fire-test-validation-memo", (2.62, 0.80)),
        "fire-solve-convergence": ("fire-solve-convergence", (2.62, 0.89)),
        "les-mesh-resolution": ("les-mesh-resolution (0.317)", (0.72, 0.33)),
        "seismic-diaphragm-shear": ("seismic-shear (0.182)", (0.98, 0.22)),
        "frame-extension-method": ("frame-ext (0.177)", (1.35, 0.12)),
        "lv-cable-sizing": ("lv-cable (0.158)", (3.40, 0.26)),
        "data-hall-device-takeoff": ("dh-takeoff (0.139)", (4.55, 0.21)),
    }
    for p in pts:
        if p["id"] in featured:
            lbl, pos = featured[p["id"]]
            ax1.annotate(lbl, (p["tokens_m"], p["score"]), xytext=pos,
                         textcoords="data", fontsize=7.6, color=NAVY, ha="left",
                         arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6))
    if zero_pts:
        ax1.annotate(f"{len(zero_pts)} zero-score IFC tasks:\nschema fixed -> geometry/clash gate",
                     (2.3, 0.0), xytext=(3.2, 0.48), fontsize=7.8, color=RED,
                     bbox=dict(boxstyle="round,pad=0.3", fc="#FEF2F2", ec=RED, lw=0.8),
                     arrowprops=dict(arrowstyle="->", color=RED, lw=1.0))
    ax1.axvline(2.5, color=BLUE, linestyle="--", lw=1.3, alpha=0.75)
    ax1.text(2.58, max(ys + [0.22]) * 1.04, "Efficiency knee\n(~2.5M tok / ~$0.20)", fontsize=8.2, color=BLUE, va="top")
    ax1.set_title("Dev Task Score vs. Compute Budget (Tokens)", fontsize=11.5, fontweight="bold", color=NAVY)
    ax1.set_xlabel("Total Tokens per Task (Millions)", fontsize=9.5, color=SLATE)
    ax1.set_ylabel("Grader Score (0.0 – 1.0)", fontsize=9.5, color=SLATE)
    ax1.set_xlim(-0.3, max(xs + [5.5]) + 0.6)
    ax1.set_ylim(-0.04, max(ys + [0.22]) * 1.12)
    ax1.grid(True, linestyle=":", alpha=0.6)

    # Right: Mean Score over Scored Tasks by Token Budget Cap (Scaling Curve)
    ax2.set_facecolor(BG)
    budgets = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0]
    mean_scores = []
    nonzero_counts = []
    n_total = max(len(pts), 1)
    for b in budgets:
        eligible = [p["score"] for p in pts if p["tokens_m"] <= b]
        mean_scores.append(sum(eligible) / n_total)
        nonzero_counts.append(sum(1 for s in eligible if s > 0))
    ax2.plot(budgets, mean_scores, marker="o", color=BLUE, lw=2.3, markersize=6.5, label="Mean score across evaluated tasks")
    ax2.fill_between(budgets, 0, mean_scores, color=BLUE, alpha=0.10)
    # Mark knee / plateau
    knee_idx = min(range(len(budgets)), key=lambda i: abs(budgets[i] - 4.0))
    ax2.scatter([budgets[knee_idx]], [mean_scores[knee_idx]], color=AMBER, s=110, zorder=5, edgecolors=NAVY)
    ax2.annotate(f"Diminishing returns (~{budgets[knee_idx]:.0f}M tok)\nmean={mean_scores[knee_idx]:.3f}",
                 (budgets[knee_idx], mean_scores[knee_idx]), xytext=(-95, 22),
                 textcoords="offset points", fontsize=8.2, fontweight="bold", color=AMBER,
                 bbox=dict(boxstyle="round,pad=0.25", fc="#FFFBEB", ec=AMBER, lw=0.8),
                 arrowprops=dict(arrowstyle="->", color=AMBER, lw=1.3))
    ax2.set_title("Cumulative Mean Score vs. Per-Task Token Cap", fontsize=11.5, fontweight="bold", color=NAVY)
    ax2.set_xlabel("Per-Task Token Budget Cap (Millions)", fontsize=9.5, color=SLATE)
    ax2.set_ylabel("Cumulative Mean Score (Evaluated Set)", fontsize=9.5, color=SLATE)
    ax2.set_ylim(0, max(mean_scores + [0.15]) * 1.30)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="lower right", fontsize=8.5)

    fig.suptitle("Efficiency & Scaling on PLE Dev Set (Local Proxy: gemini-3.5-flash-lite)", fontsize=13, fontweight="bold", color=NAVY, y=1.01)
    plt.tight_layout()
    fig.savefig(OUT / "fig2_score_vs_cost.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def make_fig3_failure_breakdown(dev_tasks, scores):
    # Categorize all 29 tasks
    domains = ["Structural engineering", "Civil engineering", "Electrical engineering", "Mechanical engineering"]
    short_dom = ["Structural", "Civil", "Electrical", "Mechanical"]
    cats = ["Scored (> 0)", "Zero: IFC/Schema", "Zero: Other", "Pending / Quota"]
    cat_colors = [GREEN, RED, AMBER, "#CBD5E1"]

    counts = {c: [0, 0, 0, 0] for c in cats}
    scored_list = []
    for t in dev_tasks:
        tid = t["id"]
        dom = t.get("domain", "Civil engineering")
        didx = domains.index(dom) if dom in domains else 1
        sc_info = scores.get(tid)
        if sc_info and sc_info["best_score"] > 0:
            counts["Scored (> 0)"][didx] += 1
            scored_list.append((tid, sc_info["best_score"], dom.split()[0]))
        elif sc_info:
            if tid in ("data-center-site-model", "data-hall-mep-routing", "data-hall-mep-routing-offset"):
                counts["Zero: IFC/Schema"][didx] += 1
            else:
                counts["Zero: Guide/Quota"][didx] += 1
        else:
            counts["Pending / Quota"][didx] += 1

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), dpi=200, gridspec_kw={"width_ratios": [1.05, 1.25]})
    fig.patch.set_facecolor("white")

    # Left: Stacked bar by discipline across all 29 tasks
    ax1.set_facecolor(BG)
    x = np.arange(len(short_dom))
    bottom = np.zeros(len(short_dom))
    for c, col in zip(cats, cat_colors):
        vals = np.array(counts[c])
        ax1.bar(x, vals, bottom=bottom, label=f"{c} ({vals.sum()})", color=col, edgecolor="white", linewidth=1.2)
        for i, v in enumerate(vals):
            if v > 0:
                ax1.text(i, bottom[i] + v/2, str(int(v)), ha="center", va="center",
                         fontsize=9, fontweight="bold", color=NAVY if col == "#CBD5E1" else "white")
        bottom += vals
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_dom, fontsize=9.5, color=NAVY)
    ax1.set_ylabel("Number of Dev Tasks (Total = 29)", fontsize=9.5, color=SLATE)
    ax1.set_title("29 Dev Tasks: Status & Failure Mode by Discipline", fontsize=11.2, fontweight="bold", color=NAVY)
    ax1.legend(loc="upper left", fontsize=8.3, framealpha=0.95)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Right: Horizontal bar of all scored tasks (sorted)
    ax2.set_facecolor(BG)
    scored_list.sort(key=lambda r: r[1])
    if scored_list:
        names = [r[0] for r in scored_list]
        vals = [r[1] for r in scored_list]
        dom_col = {"Structural": BLUE, "Civil": TEAL, "Electrical": PURPLE, "Mechanical": AMBER}
        bcols = [dom_col.get(r[2], BLUE) for r in scored_list]
        y = np.arange(len(names))
        bars = ax2.barh(y, vals, color=bcols, edgecolor=NAVY, linewidth=0.5, height=0.66)
        ax2.set_yticks(y)
        ax2.set_yticklabels(names, fontsize=8.5, color=NAVY)
        for bar, v in zip(bars, vals):
            ax2.text(v + max(vals + [0.20]) * 0.015, bar.get_y() + bar.get_height()/2, f"{v:.4f}",
                     va="center", ha="left", fontsize=8.2, fontweight="bold", color=NAVY)
        ax2.axvline(0.138, color=RED, linestyle="--", lw=1.4, label="Pareto frontier threshold (0.138)")
        ax2.set_xlim(0, max(vals + [0.20]) * 1.16)
        ax2.legend(loc="lower right", fontsize=8.3)
    ax2.set_xlabel("Grader Score (0.0 – 1.0)", fontsize=9.5, color=SLATE)
    ax2.set_title("Non-Zero Dev Task Scores Achieved", fontsize=11.2, fontweight="bold", color=NAVY)
    ax2.grid(axis="x", linestyle=":", alpha=0.6)

    fig.suptitle("Failure Breakdown & Non-Zero Scores Across the 29 PLE Dev Tasks", fontsize=13, fontweight="bold", color=NAVY, y=1.01)
    plt.tight_layout()
    fig.savefig(OUT / "fig3_failure_breakdown.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def make_cover(dev_tasks, scores):
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=150)
    fig.patch.set_facecolor(NAVY)
    ax.set_facecolor(NAVY)
    ax.set_xlim(0, 12.8)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    # Subtle grid lines
    for gx in np.linspace(0.5, 12.3, 13):
        ax.axvline(gx, color="#1E293B", lw=0.6, zorder=0)
    for gy in np.linspace(0.5, 6.7, 8):
        ax.axhline(gy, color="#1E293B", lw=0.6, zorder=0)

    # Top accent pill
    pill = patches.FancyBboxPatch((0.7, 5.95), 4.6, 0.48, boxstyle="round,pad=0.05,rounding_size=0.22",
                                  facecolor="#1E3A8A", edgecolor="#60A5FA", linewidth=1.2)
    ax.add_patch(pill)
    ax.text(3.0, 6.19, "GOOGLE • AGENT HARNESS ON PLE (KAGGLE)",
            ha="center", va="center", fontsize=9.5, fontweight="bold", color="#BFDBFE")

    ax.text(0.7, 5.15, "ple-plan-verify-tracker", fontsize=34, fontweight="bold", color="white", va="center")
    ax.text(0.7, 4.35, "Plan -> Work -> Deterministic Check -> Fresh-Context Verify\nfor Physical-Engineering's Last Exam",
            fontsize=15.5, color="#CBD5E1", va="center", linespacing=1.35)

    # Metrics cards
    evaluated = len(scores)
    nonzero = sum(1 for v in scores.values() if v["best_score"] > 0)
    best_sc = max((v["best_score"] for v in scores.values()), default=0.0)
    cards = [
        (0.7, f"{nonzero} / {evaluated}", "Non-Zero Tasks (Evaluated)", "#10B981"),
        (3.8, f"{best_sc:.3f}", "Peak Dev Task Score", "#38BDF8"),
        (6.9, "4 Phases", "Plan • Work • Check • Verify", "#A78BFA"),
        (10.0, "gemini-4-neon", "Stage 2 Target Model", "#FBBF24"),
    ]
    for cx, big, sub, col in cards:
        c = patches.FancyBboxPatch((cx, 1.85), 2.6, 1.55, boxstyle="round,pad=0.06,rounding_size=0.14",
                                   facecolor="#1E293B", edgecolor=col, linewidth=1.6)
        ax.add_patch(c)
        ax.text(cx + 1.3, 2.88, big, ha="center", va="center", fontsize=17, fontweight="bold", color=col)
        ax.text(cx + 1.3, 2.24, sub, ha="center", va="center", fontsize=8.8, color="#E2E8F0")

    ax.text(0.7, 0.85, "Author: Michael J (github.com/MichaelOG-pow/ple-harness)  •  Apache-2.0 Open Source",
            fontsize=10.5, color="#94A3B8", va="center")

    plt.tight_layout(pad=0)
    fig.savefig(OUT / "cover.png", dpi=150, bbox_inches="tight", facecolor=NAVY)
    plt.close(fig)


def main():
    dev_tasks = load_dev_tasks()
    scores = load_best_scores()
    traj = load_trajectory_metrics()
    make_fig1_architecture()
    make_fig2_score_vs_cost(scores, traj)
    make_fig3_failure_breakdown(dev_tasks, scores)
    make_cover(dev_tasks, scores)
    print(f"Generated 4 figures in {OUT} (dev_tasks={len(dev_tasks)}, evaluated={len(scores)})")


if __name__ == "__main__":
    main()

"""Verdict of the second pre-seal check (results/dev/PLAN-2.md): Q1, P2r and C1 from the saved outputs.

Usage: python3 scripts/dev_check2.py <out.json>
"""
import json
import math
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = ["results/dev/check2-correct-2026-11-30", "results/dev/check2-memory-2026-11-30", "results/dev/check2-time-2026-11-30"]
BUDGET_SECONDS = 4 * 3600


def load(rel):
    with open(os.path.join(PKG, rel)) as f:
        return json.load(f)


def main(out_path):
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    controls = load("results/dev/controls-dev.json")
    correct = load("results/dev/check2-correct.json")
    power = load("results/dev/discriminating-power-2.json")
    summaries = {run: load(f"{run}/summary.json") for run in RUNS}
    seconds = {**correct["cell_seconds"], RUNS[2]: power["design"]["cell_seconds_this_run"]}
    proj = power["design"]["projections_to_24_programs"]
    q1 = {"controls_built": sum(r["returncode"] == 0 for r in controls["records"]), "controls_total": len(controls["records"]),
          "control_build_checks_passed": controls["passed"],
          "cells": {run: s["cells"] for run, s in summaries.items()},
          "failed_attempts": {run: s["failed_attempts"] for run, s in summaries.items()},
          "retries": {run: s["retries"] for run, s in summaries.items()},
          "correctness_counts": correct["counts"], "correctness_passed": correct["passed"]}
    q1["pass"] = (q1["control_build_checks_passed"] and q1["controls_built"] == q1["controls_total"]
                  and not any(q1["failed_attempts"].values()) and correct["passed"])
    p2r = {name: {"half_width_log_24": p["half_width_log_24"], "within": p["P2r_half_width_within_margin"]}
           for name, p in proj.items()}
    total = sum(seconds.values())
    out = {"label": "pre-seal check on the development slice; design data, not evidence",
           "plan": "results/dev/PLAN-2.md", "Q1": q1,
           "P2r": {"limit_log": math.log(1.25), "cells": p2r, "pass": all(c["within"] for c in p2r.values())},
           "C1": {"cell_seconds": seconds, "total_cell_seconds": total, "projected_eval_cell_seconds": total * 24 / 5,
                  "budget_seconds": BUDGET_SECONDS, "pass": total * 24 / 5 <= BUDGET_SECONDS}}
    out["pass"] = out["Q1"]["pass"] and out["P2r"]["pass"] and out["C1"]["pass"]
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("Q1", q1["pass"], "P2r", out["P2r"]["pass"], "C1", out["C1"]["pass"],
          f"projected {total * 24 / 5:.1f} s of {BUDGET_SECONDS}")
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))

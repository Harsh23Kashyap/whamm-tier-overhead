"""Authored diagnostic, not sealed: the number of programs behind each geometric-mean relative
overhead in S1 (analysis.json stores the means but not their counts), recomputed with the sealed
analysis code and checked against the stored means.

Usage: python3 scripts/diag_ro_counts.py <time_run> <correct.json> <analysis.json> <out.json>
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_analyze as ea  # noqa: E402
import protocol_common as pc  # noqa: E402


def main(time_run, correct_path, analysis_path, out_path):
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    plan = ea.read_json(os.path.join(time_run, "plan.json"))
    tm = ea.Timing(ea.load_time_run(time_run), plan["programs"])
    ok_pair, ok_control, ok_dense = ea.correctness_flags(ea.read_json(correct_path))
    stored = ea.read_json(analysis_path)["secondary"]["s1"]
    out = {"label": "authored diagnostic",
           "inputs": {time_run + "/plan.json": pc.sha256(os.path.join(time_run, "plan.json")),
                      correct_path: pc.sha256(correct_path), analysis_path: pc.sha256(analysis_path)},
           "tiers": {}}
    worst = 0.0
    for tier in pc.TIERS:
        row = {}
        for key in pc.MONITORS + pc.CONTROLS:
            if key in pc.CONTROLS:
                ok = (lambda p, k=key: ok_control(p, pc.base_monitor(k)) and (k != "hotness-dense" or ok_dense(p)))
            else:
                ok = (lambda p, k=key: ok_pair(p, k))
            vals = {p: tm.ro(tier, p, key) for p in tm.programs if ok(p)}
            used = sorted(p for p, v in vals.items() if v is not None)
            gm = ea.geomean(list(vals.values()))
            worst = max(worst, abs(math.log(gm) - math.log(stored[f"{tier}/relative-overhead"][key])))
            row[key] = {"n": len(used), "geomean_ro": gm,
                        "programs_left_out": sorted(set(tm.programs) - set(used))}
        out["tiers"][tier] = row
    out["check"] = {"largest_log_gap_to_stored_means": worst, "ok": worst < 1e-9}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for tier, row in out["tiers"].items():
        print(tier, {k: (v["n"], round(v["geomean_ro"], 3)) for k, v in row.items()})
    print("check", out["check"])
    return 0 if out["check"]["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

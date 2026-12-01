"""Authored diagnostic, not sealed and not part of the primary result.

Splits each program's k into the program's speedup between tiers and the change in the
monitor's absolute overhead: with s = Tu_base / Tu_opt and a = A_opt / A_base, where
A = T - Tu, log k = log a + log s. Programs are the ones that enter the sealed primary cell,
or the M3 tier-scaling set for the minimal probes, chosen by the sealed analysis code.

Usage: python3 scripts/diag_absolute_overhead.py <time_run> <correct.json> <analysis.json> <out.json>
"""
import json
import math
import os
import statistics
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_analyze as ea  # noqa: E402
import protocol_common as pc  # noqa: E402

KEYS = pc.PRIMARY + ["hotness-min", "instr-coverage-min"]


def gm(xs):
    xs = list(xs)
    return math.exp(statistics.mean(math.log(x) for x in xs)) if xs else None


def summary(rows, field):
    vals = [r[field] for r in rows.values()]
    return {"gm": gm(vals), "min": min(vals), "max": max(vals)} if vals else None


def main(time_run, correct_path, analysis_path, out_path):
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    plan = ea.read_json(os.path.join(time_run, "plan.json"))
    tm = ea.Timing(ea.load_time_run(time_run), plan["programs"])
    ok_pair, ok_control, _ = ea.correctness_flags(ea.read_json(correct_path))
    analysis = ea.read_json(analysis_path)
    out = {"label": "authored diagnostic",
           "note": "exploratory: written after the evaluation results were seen; not separately validated",
           "inputs": {time_run + "/plan.json": pc.sha256(os.path.join(time_run, "plan.json")),
                      correct_path: pc.sha256(correct_path), analysis_path: pc.sha256(analysis_path)},
           "engines": {}}
    worst_gap = 0.0
    for eng, (b, o) in pc.ENGINES.items():
        speed = {p: tm.tu[(b, p)] / tm.tu[(o, p)] for p in tm.programs if tm.tu.get((b, p)) and tm.tu.get((o, p))}
        res = {"tiers": [b, o], "program_speedup_all_usable": {"n": len(speed), **summary(
            {p: {"s": v} for p, v in speed.items()}, "s")}, "keys": {}}
        for key in KEYS:
            mon = key.removesuffix("-min")
            if key.endswith("-min"):
                xs, _ = ea.k_values(tm, eng, key, lambda p, m=mon: ok_pair(p, m) and ok_control(p, m))
                sealed = analysis["m3"]["tier_scaling"][f"{eng}/{mon}"]["K_min"]
            else:
                xs, _ = ea.k_values(tm, eng, key, lambda p, m=mon: ok_pair(p, m))
                cell = analysis["primary"]["cells"][f"{eng}/{key}"]
                sealed = cell["K"]
                worst_gap = max([worst_gap] + [abs(cell["log_k"][p] - v) for p, v in xs.items()])
            rows = {}
            for p, log_k in xs.items():
                a = (tm.value(o, p, key) - tm.tu[(o, p)]) / (tm.value(b, p, key) - tm.tu[(b, p)])
                rows[p] = {"log_k": log_k, "abs_overhead_ratio": a, "program_speedup": speed[p]}
                worst_gap = max(worst_gap, abs(log_k - math.log(a) - math.log(speed[p])))
            k = math.exp(statistics.mean(r["log_k"] for r in rows.values()))
            worst_gap = max(worst_gap, abs(math.log(k) - math.log(sealed)))
            res["keys"][key] = {
                "n": len(rows), "K": k,
                "program_speedup": summary(rows, "program_speedup"),
                "abs_overhead_ratio": summary(rows, "abs_overhead_ratio"),
                "programs_abs_overhead_fell": sum(r["abs_overhead_ratio"] < 1 for r in rows.values()),
                "programs_abs_overhead_rose": sum(r["abs_overhead_ratio"] > 1 for r in rows.values()),
                "per_program": rows}
        out["engines"][eng] = res
    out["check"] = {"largest_log_gap_to_sealed_values_and_identity": worst_gap, "ok": worst_gap < 1e-9}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for eng, res in out["engines"].items():
        sp = res["program_speedup_all_usable"]
        print(f"{eng}: program speedup gm {sp['gm']:.3f} over {sp['n']} programs")
        for key, r in res["keys"].items():
            print(f"  {key:20s} n={r['n']:2d} K={r['K']:.3f} speedup={r['program_speedup']['gm']:.3f} "
                  f"abs_ratio={r['abs_overhead_ratio']['gm']:.3f} fell={r['programs_abs_overhead_fell']} "
                  f"rose={r['programs_abs_overhead_rose']}")
    print("check", out["check"])
    return 0 if out["check"]["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

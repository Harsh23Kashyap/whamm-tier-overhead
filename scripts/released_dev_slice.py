"""Released Whamm rewriting overheads for the five development-slice programs only.

Two measures come from the artifact's released CSVs (commit e393f5eb6d82):
  process: run_time:mean of the full (report-enabled) module over the uninstrumented
           run, whole-process wall time, as in the paper's Fig. 8.
  exec:    Wizard's main:time_us metric of the --no-report module ("calc-report" rows)
           over the uninstrumented main:time_us. Wizard's jit mode compiles before
           main starts, so this is execution time only, the quantity our timers measure.
The 24 evaluation-cohort programs are skipped on purpose.

Usage: python3 scripts/released_dev_slice.py <artifact-dir> <out.json>
"""
import csv
import hashlib
import json
import math
import os
import sys

SHA256 = {
    "resources/orig-results/polybench-fmks.csv": "49e9bbc086ebe62b5c0748fedbfd3abac25fac87ebb43772da88ecb9ee152b4e",
    "resources/orig-results/polybench-opts.csv": "4bb360dbbc8cc54582b0b577d2a87dae5be5c91218dfa163aecdf8ab017ee7c6",
    "resources/suites/polybench/sorted.txt": "07ec598ce97126693556d7cf4f7b35ce50a9f986553762f0184ce78e53af3c03",
}
DEV_POSITIONS = (3, 9, 15, 21, 27)
MONITORS = ["mem-access", "instr-coverage", "cache-sim", "hotness", "icount", "imix",
            "call-graph", "loop-tracer", "branches", "basic-blocks"]
PRIMARY = ["icount", "imix", "hotness", "basic-blocks", "instr-coverage"]
TIERS = {"jit": ("jit-default", "base_jit"), "int": ("int-default", "base_int")}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def num(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def geomean(values):
    if not values or any(v is None or v <= 0 for v in values):
        return None
    return math.exp(sum(math.log(v) for v in values) / len(values))


def ranks(scores):
    order = sorted(scores, key=lambda m: -scores[m])
    return {m: i + 1 for i, m in enumerate(order)}


def main(art, out_path):
    hashes = {}
    for rel, digest in SHA256.items():
        got = sha256(os.path.join(art, rel))
        if got != digest:
            sys.exit(f"{rel}: sha256 {got} does not match")
        hashes[rel] = got
    with open(os.path.join(art, "resources/suites/polybench/sorted.txt")) as f:
        order = [line.strip() for line in f if line.strip()]
    dev = [order[p - 1] for p in DEV_POSITIONS]
    with open(os.path.join(art, "resources/orig-results/polybench-opts.csv")) as f:
        rows = list(csv.DictReader(f))
    table = {}
    for r in rows:
        name = r["benchmark:name"].removesuffix(".wasm")
        if name not in dev:
            continue
        key = (r["config:experiment"], r["config:run_mode"], r["config:special"], r["config:monitor"], name)
        table[key] = {"process_s": num(r["run_time:mean"]), "main_us": num(r["wiz_metrics_main:time_us"]),
                      "errored": r.get("run_errored") == "True", "timed_out": r.get("run_timed_out") == "True"}

    out = {"label": "released-output replay", "inputs_sha256": hashes,
           "dev_slice": {"positions_in_sorted_txt": list(DEV_POSITIONS), "programs": dev},
           "base": {}, "per_program": {}, "per_monitor": {}, "flags": []}
    for tier, (mode, base_mode) in TIERS.items():
        out["base"][tier] = {p: table[("base-run", base_mode, "", "", p)] for p in dev}
    for mon in MONITORS:
        out["per_program"][mon] = {}
        for p in dev:
            entry = {}
            for tier, (mode, _) in TIERS.items():
                base = out["base"][tier][p]
                full = table.get(("whamm_rewrite", mode, "", mon, p))
                quiet = table.get(("whamm_rewrite", mode, "calc-report", mon, p))
                for rec, what in ((full, "full"), (quiet, "noreport")):
                    if rec and (rec["errored"] or rec["timed_out"]):
                        out["flags"].append(f"{mon} {p} {tier} {what}: errored or timed out")
                entry[f"ro_process_{tier}"] = (full["process_s"] / base["process_s"]
                                               if full and not full["timed_out"] else None)
                entry[f"ro_exec_{tier}"] = (quiet["main_us"] / base["main_us"]
                                            if quiet and quiet["main_us"] and not quiet["timed_out"] else None)
                entry[f"ro_exec_full_{tier}"] = (full["main_us"] / base["main_us"]
                                                 if full and full["main_us"] and not full["timed_out"] else None)
            out["per_program"][mon][p] = entry
        summary = {}
        for key in ("ro_process_jit", "ro_exec_jit", "ro_exec_full_jit", "ro_process_int", "ro_exec_int"):
            vals = [out["per_program"][mon][p][key] for p in dev]
            summary[key] = geomean(vals)
            summary[key + "_n"] = sum(v is not None for v in vals)
        for measure in ("process", "exec"):
            jit, intp = summary[f"ro_{measure}_jit"], summary[f"ro_{measure}_int"]
            summary[f"jit_over_int_{measure}"] = jit / intp if jit and intp else None
        out["per_monitor"][mon] = summary
    for key in ("ro_process_jit", "ro_exec_jit"):
        scores = {m: out["per_monitor"][m][key] for m in MONITORS if out["per_monitor"][m][key]}
        out[f"rank_{key}"] = ranks(scores)
    shift = {m: out["per_monitor"][m]["jit_over_int_exec"] for m in PRIMARY}
    out["primary_monitors"] = PRIMARY
    out["jit_over_int_exec_primary"] = shift
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for m in MONITORS:
        s = out["per_monitor"][m]
        print(f"{m:15s} process_jit {s['ro_process_jit']:9.2f}  exec_jit {s['ro_exec_jit'] or float('nan'):9.2f}  "
              f"process_int {s['ro_process_int'] or float('nan'):9.2f}  exec_int {s['ro_exec_int'] or float('nan'):9.2f}  "
              f"jit/int exec {s['jit_over_int_exec'] or float('nan'):6.2f}  n {s['ro_exec_jit_n']}/{s['ro_exec_int_n']}")
    print("flags:", out["flags"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

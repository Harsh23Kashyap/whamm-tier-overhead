"""Post hoc look at why the dev-slice interval for K is wide (exploratory, not a pre-stated check).

Splits the bootstrap spread of log K into a program part (resample programs,
cell values fixed) and a run part (programs fixed, resample the runs inside each
cell), and recomputes K, per class and pooled, under two cell rules: the median of
timed runs 1 to 5 (the stated rule) and the median of runs 6 to 10 (five more runs
of warm-up). Same k definition, floor and seed as scripts/dev_analyze.py.

Usage: python3 scripts/dev_variance.py <power_run> <out.json>
"""
import json
import math
import os
import random
import statistics
import sys

SEED = 20261130
RESAMPLES = 4000
DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]
PRIMARY = ["icount", "imix", "hotness", "basic-blocks", "instr-coverage"]
CLASSES = {"all": PRIMARY, "global": ["icount", "imix"], "per_site": ["hotness", "basic-blocks", "instr-coverage"]}
PAIRS = {"wasmtime": ("winch", "cranelift"), "v8": ("liftoff", "turbofan")}
RULES = {"runs_1_to_5": slice(0, 5), "runs_6_to_10": slice(5, 10)}


def load(run_dir):
    cells = {}
    root = os.path.join(run_dir, "cells")
    for tier in os.listdir(root):
        for program in os.listdir(os.path.join(root, tier)):
            for name in os.listdir(os.path.join(root, tier, program)):
                with open(os.path.join(root, tier, program, name)) as f:
                    cells[(tier, program, name.removesuffix(".json"))] = json.load(f)["run_ns"]
    return cells


def log_k_mean(values, programs, bt, ot, monitors):
    logs = []
    for idx, p in enumerate(programs):
        tu_b = math.sqrt(values(idx, bt, p, "base") * values(idx, bt, p, "base-post"))
        tu_o = math.sqrt(values(idx, ot, p, "base") * values(idx, ot, p, "base-post"))
        for m in monitors:
            ro_b = values(idx, bt, p, f"{m}-noreport") / tu_b
            ro_o = values(idx, ot, p, f"{m}-noreport") / tu_o
            if ro_b >= 1.05 and ro_o > 1:
                logs.append(math.log((ro_o - 1) / (ro_b - 1)))
    return sum(logs) / len(logs)


def main(run_dir, out_path):
    cells = load(run_dir)
    rng = random.Random(SEED)
    out = {"label": "exploratory, development slice, after the pre-stated check", "run": run_dir, "resamples": RESAMPLES,
           "engines": {}}
    for engine, (bt, ot) in PAIRS.items():
        out["engines"][engine] = {}
        for rule, sl in RULES.items():
            fixed = {k: statistics.median(v[sl]) for k, v in cells.items()}
            entry = {}
            for cls, mons in CLASSES.items():
                point = log_k_mean(lambda i, t, p, v: fixed[(t, p, v)], DEV, bt, ot, mons)
                prog, run = [], []
                for _ in range(RESAMPLES):
                    progs = [rng.choice(DEV) for _ in DEV]
                    prog.append(log_k_mean(lambda i, t, p, v: fixed[(t, p, v)], progs, bt, ot, mons))
                    cache = {}

                    def resampled(i, t, p, v):
                        if (t, p, v) not in cache:
                            runs = cells[(t, p, v)][sl]
                            cache[(t, p, v)] = statistics.median([rng.choice(runs) for _ in runs])
                        return cache[(t, p, v)]
                    run.append(log_k_mean(resampled, DEV, bt, ot, mons))
                sd_prog, sd_run = statistics.stdev(prog), statistics.stdev(run)
                entry[cls] = {"K": math.exp(point), "sd_log_programs": sd_prog, "sd_log_runs": sd_run,
                              "projected_half_width_log_24_programs": 1.96 * sd_prog * math.sqrt(len(DEV) / 24)}
            out["engines"][engine][rule] = entry
            print(engine, rule, {c: (round(e["K"], 3), round(e["sd_log_programs"], 3), round(e["sd_log_runs"], 4),
                                     round(e["projected_half_width_log_24_programs"], 3)) for c, e in entry.items()})
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])

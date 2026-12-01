"""Re-score the run-time means released with the Whamm OOPSLA 2025 artifact.

Reads resources/orig-results/polybench-fmks.csv and polybench-opts.csv from the
artifact (https://github.com/ejrgilbert/oopsla2025-whamm-artifact, commit
e393f5eb6d82), checks their sha256, and writes one JSON file of derived numbers.
Nothing here runs a benchmark: every value comes from the released means.

Usage: python3 scripts/replay_released_csvs.py <orig-results-dir> <out.json>
"""
import csv
import hashlib
import json
import math
import os
import statistics
import sys

EXPECTED_SHA256 = {
    "polybench-fmks.csv": "49e9bbc086ebe62b5c0748fedbfd3abac25fac87ebb43772da88ecb9ee152b4e",
    "polybench-opts.csv": "4bb360dbbc8cc54582b0b577d2a87dae5be5c91218dfa163aecdf8ab017ee7c6",
}
MONITORS = ["branches", "hotness", "icount", "imix", "cache-sim", "mem-access",
            "loop-tracer", "basic-blocks", "instr-coverage", "call-graph"]
TIERS = {"jit-default": "base_jit", "int-default": "base_int"}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def as_float(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def geomean(values):
    values = [v for v in values if v is not None and v > 0]
    if not values:
        return None, 0
    return math.exp(sum(math.log(v) for v in values) / len(values)), len(values)


def quantile(sorted_vals, q):
    # Linear interpolation, the numpy default that pandas.qcut uses.
    pos = (len(sorted_vals) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def tertiles(base_jit):
    # Same split as utils.make_thirds_jit in the artifact: qcut on uninstrumented JIT time.
    vals = sorted(base_jit.values())
    q1, q2 = quantile(vals, 1 / 3), quantile(vals, 2 / 3)
    return {b: (1 if t <= q1 else 2 if t <= q2 else 3) for b, t in base_jit.items()}


def index(rows):
    table = {}
    for r in rows:
        key = (r["config:experiment"], r["config:monitor"], r["config:run_mode"],
               r["config:special"], r["benchmark:name"])
        table[key] = (as_float(r["run_time:mean"]), r.get("run_timed_out") == "True")
    return table


def main(src_dir, out_path):
    hashes = {}
    for name, digest in EXPECTED_SHA256.items():
        got = sha256(os.path.join(src_dir, name))
        if got != digest:
            sys.exit(f"{name}: sha256 {got} does not match the released file")
        hashes[name] = got
    with open(os.path.join(src_dir, "polybench-fmks.csv")) as f:
        fmks = list(csv.DictReader(f))
    with open(os.path.join(src_dir, "polybench-opts.csv")) as f:
        opts = list(csv.DictReader(f))
    fm, op = index(fmks), index(opts)

    base = {mode: {r["benchmark:name"]: as_float(r["run_time:mean"])
                   for r in fmks if r["config:experiment"] == "base-run" and r["config:run_mode"] == mode}
            for mode in ("base_jit", "base_int")}
    benches = sorted(base["base_jit"])
    group = tertiles(base["base_jit"])

    out = {"inputs": hashes, "benchmarks": len(benches),
           "tertile_sizes": {t: sum(1 for b in benches if group[b] == t) for t in (1, 2, 3)},
           "timed_out_rows": {"polybench-fmks.csv": sum(1 for r in fmks if r.get("run_timed_out") == "True"),
                              "polybench-opts.csv": sum(1 for r in opts if r.get("run_timed_out") == "True")},
           "base_v8_rows_present": any(r["config:run_mode"].startswith("base_v8") for r in fmks + opts),
           "uninstrumented_int_over_jit": {},
           "monitors": {}}

    ratios = sorted(base["base_int"][b] / base["base_jit"][b] for b in benches)
    out["uninstrumented_int_over_jit"] = {"min": ratios[0], "median": statistics.median(ratios), "max": ratios[-1]}

    for mon in MONITORS:
        entry = {}
        for mode, base_mode in TIERS.items():
            for exp, label in (("whamm_rewrite", "whamm"), ("orca_rewrite", "handwritten")):
                ro, timeouts = [], 0
                for b in benches:
                    t, timed_out = fm.get((exp, mon, mode, "", b), (None, False))
                    if t is None:
                        continue
                    if timed_out:
                        timeouts += 1
                        continue
                    ro.append(t / base[base_mode][b])
                gm, n = geomean(ro)
                entry[f"relative_overhead_{label}_{mode}"] = {"geomean": gm, "n": n, "timed_out": timeouts}
            for t in (1, 2, 3):
                gaps = []
                for b in benches:
                    if group[b] != t:
                        continue
                    w, w_to = fm.get(("whamm_rewrite", mon, mode, "", b), (None, False))
                    h, h_to = fm.get(("orca_rewrite", mon, mode, "", b), (None, False))
                    u = base[base_mode][b]
                    if w and h and not w_to and not h_to and h - u > 0 and w - u > 0:
                        gaps.append((w - u) / (h - u))
                gm, n = geomean(gaps)
                entry[f"gap_whamm_over_handwritten_{mode}_T{t}"] = {"geomean": gm, "n": n}
        for t in (1, 2, 3):
            shares = []
            for b in benches:
                if group[b] != t:
                    continue
                full, f_to = op.get(("whamm_rewrite", mon, "jit-default", "", b), (None, False))
                quiet, q_to = op.get(("whamm_rewrite", mon, "jit-default", "calc-report", b), (None, False))
                u = base["base_jit"][b]
                if full and quiet and not f_to and not q_to and full - u > 0:
                    shares.append((full - quiet) / (full - u))
            entry[f"report_share_whamm_jit_T{t}"] = {
                "median": statistics.median(shares) if shares else None, "n": len(shares)}
        out["monitors"][mon] = entry

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({m: {k: v for k, v in e.items() if "jit-default" in k or "report" in k}
                      for m, e in out["monitors"].items()}, indent=1, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

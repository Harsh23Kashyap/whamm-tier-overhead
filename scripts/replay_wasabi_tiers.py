"""Compare the released Wasabi run times under two V8 configurations.

The Whamm artifact runs Wasabi monitors in d8 twice: run mode "v8" adds
--liftoff-only (run-exp.py, run_wasabi) and run mode "v8-prod" uses V8's default
tiering. The released CSV has no uninstrumented V8 rows, so only the ratio of
instrumented times can be computed: T(v8-prod) / T(v8) per monitor and program.
Nothing here runs a benchmark: every value comes from the released means.

Usage: python3 scripts/replay_wasabi_tiers.py <orig-results-dir> <out.json>
"""
import csv
import hashlib
import json
import math
import os
import sys

FMKS = "polybench-fmks.csv"
FMKS_SHA256 = "49e9bbc086ebe62b5c0748fedbfd3abac25fac87ebb43772da88ecb9ee152b4e"


def as_float(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def main(src_dir, out_path):
    path = os.path.join(src_dir, FMKS)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != FMKS_SHA256:
        sys.exit(f"{FMKS}: sha256 {digest} does not match the released file")
    with open(path) as f:
        rows = [r for r in csv.DictReader(f) if r["config:experiment"] == "wasabi"]

    times = {}
    for r in rows:
        key = (r["config:monitor"], r["benchmark:name"])
        timed_out = r.get("run_timed_out") == "True"
        times.setdefault(key, {})[r["config:run_mode"]] = (as_float(r["run_time:mean"]), timed_out)

    monitors = sorted({m for m, _ in times})
    out = {"input": {FMKS: digest}, "rows": len(rows), "monitors": {}}
    for mon in monitors:
        logs, skipped = [], 0
        for (m, _), modes in times.items():
            if m != mon:
                continue
            lift, prod = modes.get("v8"), modes.get("v8-prod")
            if not lift or not prod or lift[1] or prod[1] or not lift[0] or not prod[0]:
                skipped += 1
                continue
            logs.append(math.log(prod[0] / lift[0]))
        entry = {"n": len(logs), "skipped": skipped}
        if logs:
            logs.sort()
            entry["geomean_prod_over_liftoff"] = math.exp(sum(logs) / len(logs))
            entry["min"] = math.exp(logs[0])
            entry["max"] = math.exp(logs[-1])
        out["monitors"][mon] = entry

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(out["monitors"], indent=1, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])

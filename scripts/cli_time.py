"""Whole-process wall time of `wasmtime run`, the measure behind the paper's Fig. 8.

Each run is one process, timed from just before spawn to just after exit with a
monotonic clock, stdout and stderr sent to /dev/null. The artifact used one
`hyperfine --runs 1` call per run and kept the mean of five; this keeps every run.

Usage: python3 scripts/cli_time.py --out OUT.json [--warmup W] [--runs N] -- <wasmtime command ...>
"""
import hashlib
import json
import os
import subprocess
import sys
import time


def main(argv):
    split = argv.index("--")
    opts, cmd = argv[:split], argv[split + 1:]
    out = opts[opts.index("--out") + 1]
    warmup = int(opts[opts.index("--warmup") + 1]) if "--warmup" in opts else 1
    runs = int(opts[opts.index("--runs") + 1]) if "--runs" in opts else 5
    if os.path.exists(out):
        sys.exit(f"{out} exists; results are never overwritten")
    paths = [c for c in cmd[1:] if c.endswith(".wasm") and "=" not in c]
    paths += [c.split("=", 1)[1] for prev, c in zip(cmd, cmd[1:]) if prev == "--preload"]
    inputs = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in paths}
    times, codes = [], []
    for _ in range(warmup + runs):
        t0 = time.perf_counter_ns()
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        times.append(time.perf_counter_ns() - t0)
        codes.append(proc.returncode)
    rec = {"timer": "cli_time.py", "cmd": cmd, "warmup": warmup, "runs": runs,
           "warmup_ns": times[:warmup], "run_ns": times[warmup:], "exit_codes": sorted(set(codes)),
           "input_sha256": inputs, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "x") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    return 0 if set(codes) == {0} else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

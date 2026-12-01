"""AMENDMENT-1 build check: are the timed Whamm modules reproducible, and did other report modules lose sites?

1. Rebuilds every --no-report module of the evaluation cohort with the call that
   scripts/instrument.py made (same binary, core library, scripts and user libraries) into
   private/scratch/amend1/whamm/, and compares each sha256 with results/extension/instrument-eval.json.
2. Counts the global-counter probe (global.get N, i32.const 1, i32.add, global.set N) per function
   in the evaluation build's report and --no-report modules of icount and imix, over the functions
   both modules share. The per-site monitors already have this check in controls-eval.json.

Not part of the sealed protocol; reads the sealed outputs and never writes over them.

Usage: python3 scripts/amend1_build_check.py results/extension/amendment-1/build-check.json
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD_LOG = "results/extension/instrument-eval.json"
SCRATCH = "private/scratch/amend1/whamm"
WASM_TOOLS = "../../cache/wasm-tools-1.263.0-aarch64-macos/wasm-tools"
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C"}
FUNC = re.compile(r"^  \(func \(;(\d+);\)")
GLOBAL_MONITORS = ["icount", "imix"]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def absolute(arg):
    """The build log keeps package-relative paths; the first build passed absolute ones, so this call does too."""
    if "=" in arg:
        name, path = arg.split("=", 1)
        return f"{name}={absolute(path)}"
    return os.path.join(PKG, arg) if os.path.exists(os.path.join(PKG, arg)) else arg


def increments_per_function(path):
    text = subprocess.run([WASM_TOOLS, "print", path], capture_output=True, text=True, check=True).stdout
    counts, current, window = {}, None, []
    for line in text.split("\n"):
        m = FUNC.match(line)
        if m:
            current, window = int(m.group(1)), []
            counts[current] = 0
            continue
        if current is None:
            continue
        window = (window + [line.strip()])[-4:]
        if (len(window) == 4 and window[0].startswith("global.get ") and window[1] == "i32.const 1"
                and window[2] == "i32.add" and window[3] == "global.set " + window[0].split(" ", 1)[1]):
            counts[current] += 1
    return counts


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    os.chdir(PKG)
    out_path = argv[0]
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; outputs are never overwritten")
    with open(BUILD_LOG) as f:
        log = json.load(f)
    if sha256(log["whamm"]) != log["whamm_sha256"]:
        sys.exit("the Whamm binary differs from the one in the build log")

    rebuilt = []
    for rec in log["records"]:
        if rec["variant"] != "noreport" or rec["returncode"] != 0:
            continue
        cmd = [absolute(c) for c in rec["cmd"]]
        dst = os.path.join(SCRATCH, rec["monitor"], f"{rec['program']}-noreport.wasm")
        if os.path.exists(dst):
            sys.exit(f"{dst} exists; outputs are never overwritten")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        cmd[cmd.index("-o") + 1] = os.path.join(PKG, dst)
        t0 = time.time()
        proc = subprocess.run(SANDBOX + cmd, capture_output=True, text=True, env=ENV)
        entry = {"monitor": rec["monitor"], "program": rec["program"], "returncode": proc.returncode,
                 "seconds": round(time.time() - t0, 3), "first_sha256": rec["sha256"]}
        if proc.returncode == 0 and os.path.exists(dst):
            entry["rebuilt_sha256"] = sha256(dst)
            entry["identical"] = entry["rebuilt_sha256"] == rec["sha256"]
        else:
            entry["identical"], entry["stderr_tail"] = False, proc.stderr[-400:]
        rebuilt.append(entry)
        print(f"{rec['monitor']:15s} {rec['program']:15s} identical={entry['identical']}", flush=True)

    sites = []
    for mon in GLOBAL_MONITORS:
        for prog in log_programs(log):
            paths = {kind: f"private/out/whamm/{mon}/{prog}-{kind}.wasm" for kind in ("report", "noreport")}
            counts = {kind: increments_per_function(p) for kind, p in paths.items()}
            shared = sorted(set(counts["report"]) & set(counts["noreport"]))
            differing = [{"function": i, "report": counts["report"][i], "noreport": counts["noreport"][i]}
                         for i in shared if counts["report"][i] != counts["noreport"][i]]
            sites.append({"monitor": mon, "program": prog,
                          "report_sites": sum(counts["report"][i] for i in shared),
                          "noreport_sites": sum(counts["noreport"][i] for i in shared),
                          "functions": {k: len(v) for k, v in counts.items()}, "differing_functions": differing})

    result = {
        "label": "authored diagnostic, AMENDMENT-1", "build_log": BUILD_LOG, "build_log_sha256": sha256(BUILD_LOG),
        "whamm_sha256": log["whamm_sha256"], "wasm_tools": WASM_TOOLS, "sandbox": SANDBOX[2], "env": ENV,
        "noreport_rebuild": {"modules": len(rebuilt), "identical": sum(e["identical"] for e in rebuilt),
                             "records": rebuilt},
        "global_counter_sites": {"pairs": len(sites), "equal": sum(not s["differing_functions"] for s in sites),
                                 "records": sites},
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "x") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    print(f"no-report rebuilds identical: {result['noreport_rebuild']['identical']} of {len(rebuilt)}; "
          f"global-counter pairs with equal sites: {result['global_counter_sites']['equal']} of {len(sites)}")
    return 0


def log_programs(log):
    seen = []
    for rec in log["records"]:
        if rec["program"] not in seen:
            seen.append(rec["program"])
    return seen


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

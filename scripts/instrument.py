"""Instrument PolyBench programs with the artifact's Whamm monitor scripts.

Mirrors setup_whamm_rewrite in the artifact's src/run/run-exp.py: the same
`whamm instr --core-lib ... --script ... --app ...` call, `--user-libs` for
cache-sim and loop-tracer only, and two outputs per pair: the full module and the
`--no-report` module. Outputs go to private/out/whamm/<monitor>/<program>-{report,noreport}.wasm,
because the Whamm commit used has no license. --cohort eval (the 24 programs outside the
development slice) runs only while results/freeze.json is intact and every input in
environment/inputs.lock.json matches (PROTOCOL.md).

Usage: python3 scripts/instrument.py <log.json> [--cohort dev|eval] [--monitors m1,m2]
"""
import hashlib
import json
import os
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(PKG, "private/src-clone/artifact")
WHAMM = os.path.join(PKG, "private/src-clone/whamm/target/release/whamm")
OUT = os.path.join(PKG, "private/out/whamm")
UTILS = os.path.join(ART, "resources/monitors/whamm/utils")
DSL = os.path.join(ART, "resources/monitors/whamm/dsl")
SUITE = os.path.join(ART, "resources/suites/polybench")
CORE_LIB = os.path.join(UTILS, "whamm_core.wasm")
CORE_LIB_SHA256 = "d4f47fd078ed727c37b47eb0c06165d679919720b2f1fc18ed216e5f38d81c25"

DEV_SLICE = ["gesummv", "trmm", "syr2k", "adi", "lu"]
USER_LIBS = {"cache-sim": f"cache={UTILS}/cache.wasm", "loop-tracer": f"tracer={UTILS}/tracer.wasm"}
MONITORS = ["branches", "hotness", "icount", "imix", "cache-sim", "mem-access",
            "loop-tracer", "basic-blocks", "instr-coverage", "call-graph"]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def rel(arg):
    """Package-relative form of a path argument, including the path inside NAME=PATH."""
    if "=" in arg:
        name, path = arg.split("=", 1)
        return f"{name}={rel(path)}"
    return os.path.relpath(arg, PKG) if arg.startswith(PKG) else arg


def programs(cohort):
    with open(os.path.join(SUITE, "sorted.txt")) as f:
        order = [line.strip() for line in f if line.strip()]
    if cohort == "dev":
        return DEV_SLICE
    return [p for p in order if p not in DEV_SLICE]


def main(argv):
    if not argv:
        sys.exit(__doc__)
    log_path = argv[0]
    cohort = argv[argv.index("--cohort") + 1] if "--cohort" in argv else "dev"
    monitors = argv[argv.index("--monitors") + 1].split(",") if "--monitors" in argv else MONITORS
    if sha256(CORE_LIB) != CORE_LIB_SHA256:
        sys.exit("artifact whamm_core.wasm hash mismatch")
    if cohort == "eval":
        sys.dont_write_bytecode = True
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import protocol_common as pc
        problems = pc.seal_problems() + pc.input_problems()
        if problems:
            sys.exit("refusing to instrument the evaluation cohort: " + "; ".join(problems))
    elif cohort != "dev":
        sys.exit(f"unknown cohort {cohort}")
    if os.path.exists(log_path):
        sys.exit(f"{log_path} exists; outputs are never overwritten")
    os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
    records = []
    for mon in monitors:
        for prog in programs(cohort):
            app = os.path.join(SUITE, f"{prog}.wasm")
            os.makedirs(os.path.join(OUT, mon), exist_ok=True)
            base = [WHAMM, "instr", "--core-lib", CORE_LIB, "--script", os.path.join(DSL, f"{mon}.mm"), "--app", app]
            if mon in USER_LIBS:
                base += ["--user-libs", USER_LIBS[mon]]
            for variant, extra in (("report", []), ("noreport", ["--no-report"])):
                out = os.path.join(OUT, mon, f"{prog}-{variant}.wasm")
                if os.path.exists(out):
                    sys.exit(f"{out} exists; outputs are never overwritten")
                cmd = base + extra + ["-o", out]
                t0 = time.time()
                proc = subprocess.run(cmd, capture_output=True, text=True)
                rec = {"monitor": mon, "program": prog, "variant": variant,
                       "cmd": [rel(c) for c in cmd],
                       "returncode": proc.returncode, "seconds": round(time.time() - t0, 3),
                       "stderr_tail": proc.stderr[-400:], "stdout_tail": proc.stdout[-400:]}
                if proc.returncode == 0 and os.path.exists(out):
                    rec["output"] = os.path.relpath(out, PKG)
                    rec["sha256"] = sha256(out)
                    rec["bytes"] = os.path.getsize(out)
                records.append(rec)
                print(f"{mon:15s} {prog:8s} {variant:8s} rc={proc.returncode} {rec.get('bytes', '-')}", flush=True)
    log = {"whamm": os.path.relpath(WHAMM, PKG), "whamm_sha256": sha256(WHAMM), "core_lib_sha256": CORE_LIB_SHA256,
           "cohort": cohort, "records": records}
    with open(log_path, "x") as f:
        json.dump(log, f, indent=1)
        f.write("\n")
    failed = [r for r in records if r["returncode"] != 0]
    print(f"{len(records) - len(failed)} of {len(records)} instrumentations succeeded")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

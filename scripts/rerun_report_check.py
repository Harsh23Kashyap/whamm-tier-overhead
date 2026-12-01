#!/usr/bin/env python3
"""Authored diagnostic for the clean rerun: does a report difference come from the module build or from the run?

For every correctness-run program and variant whose captured report differs between the first run and the
rerun, this runs the first run's own module once more on all 4 tiers with the rerun copy's sealed timers and
its new virtual environment. Sandbox, environment, tier flags and arguments match the correctness run, and the
working directory is this package, so the module path and argv[0] are the first run's. Each new report is
compared with the first run's capture. When they match, the harness reproduces the report of a given module,
and the difference comes from the module bytes the rerun's Whamm build produced.

Run it only after the rerun has finished; it writes private/<name>/report-check/ and the output JSON, and
refuses to overwrite either.

Usage: python3 scripts/rerun_report_check.py <name> <out.json>
"""
import hashlib
import json
import os
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = os.path.basename(PKG)
RUN = "results/extension/eval-correct-1"
NODE = "/opt/homebrew/Cellar/node@24/24.18.0/bin/node"
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}
TIERS = ["winch", "cranelift", "liftoff", "turbofan"]
V8_FLAG = {"liftoff": "--liftoff-only", "turbofan": "--no-liftoff"}
UTILS = "private/src-clone/artifact/resources/monitors/whamm/utils"
USER_LIBS = {"cache-sim": ("cache", f"{UTILS}/cache.wasm"), "loop-tracer": ("tracer", f"{UTILS}/tracer.wasm")}
MONITORS = ["icount", "imix", "hotness", "instr-coverage", "basic-blocks", "branches", "cache-sim", "call-graph", "loop-tracer"]
STAGE9_DIAG = "private/scratch/stage9-diag"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def progress(root):
    with open(os.path.join(root, RUN, "progress.jsonl")) as f:
        return {(r["program"], r["variant"], r["tier"]): r for r in map(json.loads, filter(str.strip, f)) if r["attempt"] == 0}


def module(program, variant):
    if variant == "base":
        return f"private/src-clone/artifact/resources/suites/polybench/{program}.wasm"
    key, kind = variant.rsplit("-", 1)
    root = "private/out/whamm" if key in MONITORS else "private/out/control"
    return f"{root}/{key}/{program}-{kind}.wasm"


def libs(variant):
    if variant == "base":
        return []
    key = variant.rsplit("-", 1)[0]
    mon = key[:-len("-min")] if key.endswith("-min") else key
    return [("whamm_core", f"{UTILS}/whamm_core.wasm")] + ([USER_LIBS[mon]] if mon in USER_LIBS else [])


def build_hashes(root):
    out = {}
    for rel in ("results/extension/instrument-eval.json", "results/extension/controls-eval.json"):
        with open(os.path.join(root, rel)) as f:
            out.update({r["output"]: r["sha256"] for r in json.load(f)["records"] if r.get("returncode") == 0})
    return out


def lines(path):
    with open(path, "rb") as f:
        return f.read().splitlines()


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    name, out = argv
    copy = os.path.join(PKG, "private", name, "projects", SLUG)
    work = f"private/{name}/report-check"
    out_path = out if os.path.isabs(out) else os.path.join(PKG, out)
    if os.path.exists(out_path) or os.path.exists(os.path.join(PKG, work)):
        sys.exit("refusing to overwrite an earlier report check")
    if not os.path.exists(os.path.join(PKG, "private", name, "run.json")):
        sys.exit(f"private/{name} has no finished rerun")
    first, rerun = progress(PKG), progress(copy)
    differing = sorted({key[:2] for key in set(first) | set(rerun)
                        if (first.get(key) or {}).get("stdout_sha256") != (rerun.get(key) or {}).get("stdout_sha256")})
    h1, h2 = build_hashes(PKG), build_hashes(copy)
    os.chdir(PKG)
    record = {"label": "authored diagnostic", "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "question": "for each correctness-run report that differs between the runs, does the first run's own module reproduce its report in the rerun environment?",
              "differing_pairs": [list(x) for x in differing], "checks": []}
    for program, variant in differing:
        app = module(program, variant)
        entry = {"program": program, "variant": variant, "module": app,
                 "first_module_sha256": h1.get(app, sha256(app) if variant == "base" else None),
                 "rerun_module_sha256": h2.get(app, sha256(os.path.join(copy, app)) if variant == "base" else None),
                 "tiers": {}}
        lib_args = [x for n, p in libs(variant) for x in ("--lib", f"{n}={p}")]
        for tier in TIERS:
            cell = f"{work}/cells/{tier}/{program}/{variant}.json"
            cap = f"{work}/captures/{tier}/{program}/{variant}.txt"
            os.makedirs(os.path.dirname(cell), exist_ok=True)
            os.makedirs(os.path.dirname(cap), exist_ok=True)
            if tier in V8_FLAG:
                cmd = [NODE, "--no-warnings", "--expose-gc", "--no-wasm-lazy-compilation", V8_FLAG[tier], f"{copy}/scripts/v8_time.mjs"]
            else:
                cmd = [f"{copy}/environment/.venv/bin/python", f"{copy}/scripts/wt_time.py"]
            cmd += ["--tier", tier, "--app", app, *lib_args, "--warmup", "0", "--runs", "1", "--out", cell, "--stdout", cap]
            t0 = time.time()
            proc = subprocess.run(SANDBOX + cmd, capture_output=True, text=True, env=ENV)
            got = sha256(cap) if os.path.exists(cap) else None
            want, other = (first.get((program, variant, tier)) or {}), (rerun.get((program, variant, tier)) or {})
            first_cap = f"private/scratch/eval-correct-1/{tier}/{program}/{variant}.txt"
            rerun_cap = os.path.join(copy, first_cap)
            entry["tiers"][tier] = {
                "returncode": proc.returncode, "seconds": round(time.time() - t0, 2), "stderr_tail": proc.stderr[-300:],
                "module_sha256_run": json.load(open(cell)).get("app_sha256") if os.path.exists(cell) else None,
                "report_sha256": got, "first_run_report_sha256": want.get("stdout_sha256"),
                "rerun_report_sha256": other.get("stdout_sha256"),
                "reproduces_first_run_report": got is not None and got == want.get("stdout_sha256"),
                "equals_rerun_report": got is not None and got == other.get("stdout_sha256"),
                "report_lines": {"first_run": len(lines(first_cap)), "rerun": len(lines(rerun_cap)),
                                 "this_check": len(lines(cap)) if got else None},
            }
        entry["reproduced_on_all_tiers"] = all(t["reproduces_first_run_report"] for t in entry["tiers"].values())
        record["checks"].append(entry)
    diag = {}
    if os.path.isdir(STAGE9_DIAG):
        diag = {f: sha256(os.path.join(STAGE9_DIAG, f)) for f in sorted(os.listdir(STAGE9_DIAG)) if f.endswith(".wasm")}
    record["amendment_1_rebuilds"] = {
        "note": "sha256 of the symm instr-coverage modules rebuilt for AMENDMENT-1 (private/scratch/stage9-diag)",
        "files": diag,
        "rerun_report_modules_equal_to_a_rebuild": {c["module"]: sorted(f for f, h in diag.items() if h == c["rerun_module_sha256"])
                                                    for c in record["checks"]}}
    record["all_reproduced"] = bool(record["checks"]) and all(c["reproduced_on_all_tiers"] for c in record["checks"])
    record["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    print(f"{len(differing)} differing pairs; first-run report reproduced on all tiers for "
          f"{sum(c['reproduced_on_all_tiers'] for c in record['checks'])} of {len(record['checks'])}")
    return 0 if record["all_reproduced"] or not differing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

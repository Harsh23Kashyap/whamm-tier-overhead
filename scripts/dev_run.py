"""Run one development-slice plan: timing cells for the baseline and the pre-seal checks.

Every cell is a separate process (a timer from scripts/) started under a macOS
sandbox profile that denies network access, with an environment holding only PATH,
HOME (/var/empty), LANG and PYTHONDONTWRITEBYTECODE. The driver works from the
package folder and passes package-relative paths, so receipts and outputs carry no
absolute local path. Each cell leaves a gzip receipt, its timer's JSON and one line
of progress JSONL. The run directory must not exist; nothing is overwritten. Only
the five development programs are accepted.

Runs made before 30 Nov 2026 21:20 (+0530) used absolute paths and HOME inside
private/scratch; their plan.json records the driver hash they ran with.

Cell order: programs in slice order; inside a program the uninstrumented module
first and last ("base", "base-post") with the monitor variants in a seeded shuffle
between them; for each variant every tier of the plan runs back to back, in an
order rotated by the variant's position.

Usage: python3 scripts/dev_run.py <plan> <run_dir>
Plans: correct, correct-pulley, baseline-exec, baseline-cli, power-exec, power-pulley
"""
import hashlib
import json
import os
import random
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from receipt import run_with_receipt  # noqa: E402

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "private/src-clone/artifact"
SUITE = f"{ART}/resources/suites/polybench"
UTILS = f"{ART}/resources/monitors/whamm/utils"
MODS = "private/out/whamm"
PY = "environment/.venv/bin/python"
NODE = "/opt/homebrew/Cellar/node@24/24.18.0/bin/node"
WASMTIME = "../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime"
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
SEED = 20261130

DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]
SHORT3 = ["gesummv", "trmm", "syr2k"]
MON9 = ["cache-sim", "hotness", "icount", "imix", "loop-tracer", "branches", "basic-blocks",
        "instr-coverage", "call-graph"]
PRIMARY = ["icount", "imix", "hotness", "basic-blocks", "instr-coverage"]
USER_LIBS = {"cache-sim": ("cache", "cache.wasm"), "loop-tracer": ("tracer", "tracer.wasm")}
V8_FLAG = {"liftoff": "--liftoff-only", "turbofan": "--no-liftoff"}

PLANS = {
    "correct": dict(tiers=["winch", "cranelift", "liftoff", "turbofan"], programs=DEV,
                    variants=[f"{m}-report" for m in MON9] + [f"{m}-noreport" for m in MON9],
                    warmup=0, runs=1, capture=True),
    "correct-pulley": dict(tiers=["pulley"], programs=SHORT3,
                           variants=[f"{m}-report" for m in PRIMARY] + [f"{m}-noreport" for m in PRIMARY],
                           warmup=0, runs=1, capture=True),
    "baseline-exec": dict(tiers=["winch", "liftoff"], programs=DEV,
                          variants=[f"{m}-noreport" for m in MON9], warmup=1, runs=10),
    "baseline-cli": dict(tiers=["winch-cli"], programs=DEV,
                         variants=[f"{m}-report" for m in MON9], warmup=1, runs=5),
    "power-exec": dict(tiers=["winch", "cranelift", "liftoff", "turbofan"], programs=DEV,
                       variants=[f"{m}-noreport" for m in PRIMARY], warmup=1, runs=10),
    "power-pulley": dict(tiers=["pulley", "winch"], programs=SHORT3,
                         variants=[f"{m}-noreport" for m in PRIMARY], warmup=1, runs=3),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def module_and_libs(program, variant):
    if variant in ("base", "base-post"):
        return os.path.join(SUITE, f"{program}.wasm"), []
    monitor, kind = variant.rsplit("-", 1)
    libs = [("whamm_core", os.path.join(UTILS, "whamm_core.wasm"))]
    if monitor in USER_LIBS:
        name, fname = USER_LIBS[monitor]
        libs.append((name, os.path.join(UTILS, fname)))
    return os.path.join(MODS, monitor, f"{program}-{kind}.wasm"), libs


def cell_command(tier, app, libs, out, warmup, runs, stdout):
    lib_args = [x for name, path in libs for x in ("--lib", f"{name}={path}")]
    if tier in ("winch", "cranelift", "pulley"):
        cmd = [PY, "scripts/wt_time.py", "--tier", tier, "--app", app, *lib_args,
               "--warmup", str(warmup), "--runs", str(runs), "--out", out]
        return cmd + (["--stdout", stdout] if stdout else [])
    if tier in V8_FLAG:
        cmd = [NODE, "--no-warnings", "--expose-gc", "--no-wasm-lazy-compilation", V8_FLAG[tier],
               "scripts/v8_time.mjs", "--tier", tier, "--app", app, *lib_args,
               "--warmup", str(warmup), "--runs", str(runs), "--out", out]
        return cmd + (["--stdout", stdout] if stdout else [])
    if tier == "winch-cli":
        run = [WASMTIME, "run", "-C", "compiler=winch", "-C", "cache=n", "-W", "multi-memory=y",
               "--env", "TO_CONSOLE=true"]
        for name, path in libs:
            run += ["--preload", f"{name}={path}"]
        return [PY, "scripts/cli_time.py", "--out", out, "--warmup", str(warmup),
                "--runs", str(runs), "--", *run, app]
    raise SystemExit(f"unknown tier {tier}")


def cells(plan):
    rng = random.Random(SEED)
    order = []
    for program in plan["programs"]:
        if program not in DEV:
            raise SystemExit(f"{program} is not in the development slice")
        middle = list(plan["variants"])
        rng.shuffle(middle)
        variants = ["base", *middle] if plan.get("capture") else ["base", *middle, "base-post"]
        for i, variant in enumerate(variants):
            tiers = plan["tiers"][i % len(plan["tiers"]):] + plan["tiers"][:i % len(plan["tiers"])]
            for tier in tiers:
                order.append((program, variant, tier))
    return order


def main(argv):
    if len(argv) != 2 or argv[0] not in PLANS:
        sys.exit(__doc__)
    name, run_dir = argv
    plan = PLANS[name]
    run_dir = os.path.relpath(os.path.abspath(run_dir), PKG)
    os.chdir(PKG)
    if run_dir.startswith(".."):
        sys.exit("the run directory must be inside the package")
    if os.path.exists(run_dir):
        sys.exit(f"{run_dir} exists; a new run needs a new directory")
    os.makedirs(run_dir)
    scratch = os.path.join("private/scratch", os.path.basename(os.path.normpath(run_dir)))
    env = {"PATH": "/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}
    order = cells(plan)
    tools = {"wt_time.py": sha256("scripts/wt_time.py"), "v8_time.mjs": sha256("scripts/v8_time.mjs"),
             "cli_time.py": sha256("scripts/cli_time.py"), "dev_run.py": sha256("scripts/dev_run.py"),
             "node": sha256(NODE), "wasmtime_cli": sha256(WASMTIME), "uv.lock": sha256("environment/uv.lock")}
    with open(os.path.join(run_dir, "plan.json"), "x") as f:
        json.dump({"plan": name, **plan, "seed": SEED, "cells": order, "tools_sha256": tools,
                   "sandbox": SANDBOX[2], "env": env, "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")},
                  f, indent=1)
        f.write("\n")
    progress = os.path.join(run_dir, "progress.jsonl")
    failures = 0
    for n, (program, variant, tier) in enumerate(order):
        app, libs = module_and_libs(program, variant)
        out = os.path.join(run_dir, "cells", tier, program, f"{variant}.json")
        stdout = os.path.join(scratch, tier, program, f"{variant}.txt") if plan.get("capture") else None
        if stdout:
            os.makedirs(os.path.dirname(stdout), exist_ok=True)
        cmd = cell_command(tier, app, libs, out, plan["warmup"], plan["runs"], stdout)
        receipt = os.path.join(run_dir, "receipts", f"{n:04d}-{tier}-{program}-{variant}.json.gz")
        rec = run_with_receipt(SANDBOX + cmd, receipt, cwd=".", timeout=1800, env=env,
                               inputs=[app] + [p for _, p in libs])
        line = {"n": n, "program": program, "variant": variant, "tier": tier, "returncode": rec["returncode"],
                "timed_out": rec["timed_out"], "seconds": rec["seconds"],
                "out": out if os.path.exists(out) else None,
                "out_sha256": sha256(out) if os.path.exists(out) else None}
        if stdout and os.path.exists(stdout):
            line["stdout_sha256"] = sha256(stdout)
            line["stdout_bytes"] = os.path.getsize(stdout)
            with open(stdout, "rb") as f:
                line["stdout_lines"] = sum(1 for _ in f)
        failures += rec["returncode"] != 0
        with open(progress, "a") as f:
            f.write(json.dumps(line) + "\n")
        print(f"[{n + 1}/{len(order)}] {tier:9s} {program:8s} {variant:22s} rc={rec['returncode']} "
              f"{rec['seconds']:.1f}s", flush=True)
    with open(os.path.join(run_dir, "summary.json"), "x") as f:
        json.dump({"plan": name, "cells": len(order), "failed_cells": failures,
                   "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f, indent=1)
        f.write("\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

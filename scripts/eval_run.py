"""Run one plan of PROTOCOL.md: correctness, memory or timing cells for one cohort.

dev-* plans use the five development programs and are the pre-seal check. eval-* plans use
the 24 evaluation programs and start only if results/freeze.json covers PROTOCOL.md and every
sealed file still has its sealed sha256 (prt.integrity.check_seal). Every plan also needs
every input in environment/inputs.lock.json to match, and every module to match the sha256
its build log recorded. The run directory must not exist, every output is opened in
exclusive mode, and nothing is overwritten.

Each cell is one process under a sandbox profile that denies network access, with an
environment of PATH, HOME=/var/empty, LANG and PYTHONDONTWRITEBYTECODE only, and leaves a
gzip receipt, the tool's JSON and one progress line. A timing cell whose robust spread
(1.4826 times the median absolute deviation over the median of its timed runs) exceeds 5%
is measured once more into <variant>.retry.json; the first output is kept.

Cell order: programs in cohort order; inside a program "base" first, then the variants in a
seeded shuffle, with "base-mid" after half of them and "base-post" last in timing plans; each
variant runs on every tier back to back, the tier order rotated by the variant's position.
--resume continues an interrupted run only if its fingerprint (plan, cells, tool hashes,
seal and module hashes) is unchanged.

Usage: python3 scripts/eval_run.py <plan> <run_dir>
       python3 scripts/eval_run.py --resume <run_dir>
Plans: dev-correct, dev-memory, dev-time, eval-correct, eval-memory, eval-time
"""
import hashlib
import json
import os
import random
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocol_common as pc  # noqa: E402
from receipt import run_with_receipt  # noqa: E402

SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}
V8_FLAG = {"liftoff": "--liftoff-only", "turbofan": "--no-liftoff"}
PLANS = {f"{c}-{k}": (c, k) for c in ("dev", "eval") for k in ("correct", "memory", "time")}
TOOLS = ["scripts/eval_run.py", "scripts/protocol_common.py", "scripts/receipt.py", "scripts/wt_time.py",
         "scripts/v8_time.mjs", "scripts/wt_memory.py", "scripts/v8_memory.mjs", "environment/uv.lock",
         pc.INPUTS_LOCK, pc.NODE, "environment/.venv/lib/python3.14/site-packages/wasmtime/darwin-aarch64/_libwasmtime.dylib"]


def cells(programs, kind, seed=pc.SEED):
    rng = random.Random(f"{seed}/{kind}")
    order = []
    for program in programs:
        middle = pc.plan_variants(kind)
        rng.shuffle(middle)
        if kind == "time":
            half = len(middle) // 2
            variants = ["base", *middle[:half], "base-mid", *middle[half:], "base-post"]
        else:
            variants = ["base", *middle]
        for i, variant in enumerate(variants):
            r = i % len(pc.TIERS)
            for tier in pc.TIERS[r:] + pc.TIERS[:r]:
                order.append((program, variant, tier))
    return order


def cell_command(kind, tier, app, libs, out, stdout=None, dump=None):
    lib_args = [x for name, path in libs for x in ("--lib", f"{name}={path}")]
    warmup, runs = (pc.WARMUP, pc.RUNS) if kind == "time" else (0, 1)
    if tier in ("winch", "cranelift"):
        if kind == "memory":
            cmd = [pc.PY, "scripts/wt_memory.py", "--tier", tier, "--app", app, *lib_args, "--out", out]
        else:
            cmd = [pc.PY, "scripts/wt_time.py", "--tier", tier, "--app", app, *lib_args,
                   "--warmup", str(warmup), "--runs", str(runs), "--out", out]
    elif tier in V8_FLAG:
        if kind == "memory":
            cmd = [pc.NODE, "--no-warnings", "--no-wasm-lazy-compilation", V8_FLAG[tier], "scripts/v8_memory.mjs",
                   "--tier", tier, "--app", app, *lib_args, "--out", out]
        else:
            cmd = [pc.NODE, "--no-warnings", "--expose-gc", "--no-wasm-lazy-compilation", V8_FLAG[tier],
                   "scripts/v8_time.mjs", "--tier", tier, "--app", app, *lib_args,
                   "--warmup", str(warmup), "--runs", str(runs), "--out", out]
    else:
        raise SystemExit(f"unknown tier {tier}")
    if stdout:
        cmd += ["--stdout", stdout]
    if dump:
        cmd += ["--dump", dump]
    return cmd


def preconditions(cohort_name, pkg=pc.PKG):
    problems = pc.seal_problems(pkg) if cohort_name == "eval" else []
    if os.path.exists(os.path.join(pkg, pc.INPUTS_LOCK)):
        problems += pc.input_problems(pkg)
    else:
        problems.append(f"missing {pc.INPUTS_LOCK}")
    return problems


def module_status(order, cohort_name, pkg=pc.PKG):
    """Modules missing from disk (their cells are skipped) and modules whose hash disagrees with the build logs."""
    recorded = pc.recorded_module_hashes(pkg, cohort_name)
    missing, problems, hashes = set(), [], {}
    for program, variant, _ in order:
        path = pc.module_path(program, variant)
        if path in hashes or path in missing or variant in pc.BASES:
            continue
        if not os.path.exists(os.path.join(pkg, path)):
            missing.add(path)
            continue
        digest = pc.sha256(os.path.join(pkg, path))
        if recorded.get(path) != digest:
            problems.append(f"{path} does not match its build log")
        hashes[path] = digest
    return missing, problems, hashes


def fingerprint(name, order, tools, hashes, pkg=pc.PKG):
    seal = os.path.join(pkg, pc.SEAL)
    record = {"plan": name, "cells": order, "tools": tools, "modules": hashes,
              "seal": pc.sha256(seal) if os.path.exists(seal) else None}
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def needs_retry(kind, out):
    if kind != "time" or not os.path.exists(out):
        return False, None
    with open(out) as f:
        runs = json.load(f).get("run_ns") or []
    if len(runs) != pc.RUNS:
        return False, None
    spread = pc.robust_spread(runs)
    return spread > pc.SPREAD_LIMIT, spread


def run_cell(n, attempt, cell, kind, run_dir, scratch):
    program, variant, tier = cell
    app, libs = pc.module_path(program, variant), pc.libraries(variant)
    suffix = ".retry" if attempt else ""
    out = os.path.join(run_dir, "cells", tier, program, f"{variant}{suffix}.json")
    stdout = dump = None
    if kind in ("correct", "memory"):
        stdout = os.path.join(scratch, tier, program, f"{variant}.txt")
        os.makedirs(os.path.dirname(stdout), exist_ok=True)
    if kind == "memory" and pc.split_variant(variant)[0] in pc.CHECK_EXPORTS:
        dump = os.path.join(scratch, tier, program, variant)
    receipt = os.path.join(run_dir, "receipts", f"{n:04d}-{attempt}-{tier}-{program}-{variant}.json.gz")
    line = {"n": n, "attempt": attempt, "program": program, "variant": variant, "tier": tier}
    if os.path.exists(out):
        line.update(recovered=True, returncode=None, timed_out=None, seconds=None)
    else:
        cmd = cell_command(kind, tier, app, libs, out, stdout, dump)
        rec = run_with_receipt(SANDBOX + cmd, receipt, cwd=".", timeout=pc.CELL_TIMEOUT, env=ENV,
                               inputs=[app] + [p for _, p in libs])
        line.update(returncode=rec["returncode"], timed_out=rec["timed_out"], seconds=rec["seconds"])
    line["out"] = out if os.path.exists(out) else None
    line["out_sha256"] = pc.sha256(out) if os.path.exists(out) else None
    if stdout and os.path.exists(stdout):
        line["stdout_sha256"], line["stdout_bytes"] = pc.sha256(stdout), os.path.getsize(stdout)
    if dump and os.path.isdir(dump):
        line["dumps"] = {f: pc.sha256(os.path.join(dump, f)) for f in sorted(os.listdir(dump))}
    retry, spread = needs_retry(kind, out)
    if spread is not None:
        line["spread"] = spread
    return line, retry


def main(argv, pkg=pc.PKG):
    resume = argv[:1] == ["--resume"]
    if (resume and len(argv) != 2) or (not resume and (len(argv) != 2 or argv[0] not in PLANS)):
        sys.exit(__doc__)
    run_dir = os.path.relpath(os.path.abspath(argv[-1]), pkg)
    if run_dir.startswith(".."):
        sys.exit("the run directory must be inside the package")
    os.chdir(pkg)
    if resume:
        with open(os.path.join(run_dir, "plan.json")) as f:
            stored = json.load(f)
        name = stored["plan"]
        if os.path.exists(os.path.join(run_dir, "summary.json")):
            sys.exit(f"{run_dir} is complete")
    else:
        name = argv[0]
        if os.path.exists(run_dir):
            sys.exit(f"{run_dir} exists; a new run needs a new directory")
    cohort_name, kind = PLANS[name]
    problems = preconditions(cohort_name, pkg)
    if problems:
        sys.exit(f"refusing to start {name}: " + "; ".join(problems))
    programs = pc.cohort(cohort_name, pc.sorted_programs(pkg))
    order = cells(programs, kind)
    missing, problems, hashes = module_status(order, cohort_name, pkg)
    if problems:
        sys.exit(f"refusing to start {name}: " + "; ".join(problems[:5]))
    tools = {t: pc.sha256(t) for t in TOOLS}
    fp = fingerprint(name, [list(c) for c in order], tools, hashes, pkg)
    progress = os.path.join(run_dir, "progress.jsonl")
    done = set()
    if resume:
        if stored["fingerprint"] != fp:
            sys.exit("the plan, tools, seal or modules changed since this run started; start a new run")
        if os.path.exists(progress):
            with open(progress) as f:
                done = {(r["n"], r["attempt"]) for r in map(json.loads, f) if r}
    else:
        os.makedirs(run_dir)
        with open(os.path.join(run_dir, "plan.json"), "x") as f:
            json.dump({"plan": name, "cohort": cohort_name, "kind": kind, "seed": pc.SEED, "programs": programs,
                       "warmup": pc.WARMUP if kind == "time" else 0, "runs": pc.RUNS if kind == "time" else 1,
                       "cells": order, "missing_modules": sorted(missing), "modules_sha256": hashes,
                       "tools_sha256": tools, "sandbox": SANDBOX[2], "env": ENV, "fingerprint": fp,
                       "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f, indent=1)
            f.write("\n")
    scratch = os.path.join("private/scratch", os.path.basename(os.path.normpath(run_dir)))
    failures = retries = skipped = 0
    for n, cell in enumerate(order):
        if pc.module_path(cell[0], cell[1]) in missing:
            skipped += 1
            continue
        attempts = [0, 1]
        for attempt in attempts:
            if (n, attempt) in done:
                if attempt == 0:
                    retry, _ = needs_retry(kind, os.path.join(run_dir, "cells", cell[2], cell[0], f"{cell[1]}.json"))
                    if not retry:
                        break
                continue
            line, retry = run_cell(n, attempt, cell, kind, run_dir, scratch)
            failures += bool(line["timed_out"]) or line["returncode"] not in (0, None)
            retries += attempt
            with open(progress, "a") as f:
                f.write(json.dumps(line) + "\n")
            print(f"[{n + 1}/{len(order)}] {cell[2]:9s} {cell[0]:15s} {cell[1]:28s} try={attempt} "
                  f"rc={line['returncode']} {line['seconds'] or 0:.1f}s", flush=True)
            if attempt == 0 and not retry:
                break
    with open(os.path.join(run_dir, "summary.json"), "x") as f:
        json.dump({"plan": name, "cells": len(order), "skipped_cells": skipped, "failed_attempts": failures,
                   "retries": retries, "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, f, indent=1)
        f.write("\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

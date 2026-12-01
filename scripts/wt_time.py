"""Time `_start` of a WASI module under one wasmtime tier, in process.

Tiers: winch (baseline compiler), cranelift (optimizing compiler), pulley
(Cranelift emitting Pulley bytecode, run by wasmtime's interpreter). Every module
is compiled before any timing starts. Each run builds a fresh store, WASI context
and instance (libraries first, linked by name, then the application); only the
call to `_start` is inside the timer. stdout goes to /dev/null unless --stdout is
given, in which case every run writes to that file (truncated per run).

Usage: environment/.venv/bin/python scripts/wt_time.py --tier T --app APP.wasm --out OUT.json
           [--lib NAME=PATH ...] [--warmup W] [--runs N] [--stdout FILE]
           [--opt-level none|speed] [--serialize CWASM]
"""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import os
import sys
import time

import wasmtime
from wasmtime import _ffi as ffi

STRATEGY_WINCH = 2  # wasmtime_strategy_t: 0 auto, 1 cranelift, 2 winch (wasmtime/config.h)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def make_engine(tier, opt_level):
    cfg = wasmtime.Config()
    cfg.wasm_multi_memory = True
    if tier == "winch":
        ffi.wasmtime_config_strategy_set(cfg.ptr(), STRATEGY_WINCH)
    elif tier == "cranelift":
        cfg.strategy = "cranelift"
    elif tier == "pulley":
        cfg.strategy = "cranelift"
        cfg.target = "pulley64"
    else:
        raise SystemExit(f"unknown tier {tier}")
    if opt_level and tier != "winch":
        cfg.cranelift_opt_level = opt_level
    return wasmtime.Engine(cfg)


def compile_module(engine, path):
    data = open(path, "rb").read()
    t0 = time.perf_counter_ns()
    module = wasmtime.Module(engine, data)
    return module, time.perf_counter_ns() - t0


def one_run(engine, libs, app, argv0, stdout):
    store = wasmtime.Store(engine)
    wasi = wasmtime.WasiConfig()
    wasi.argv = [argv0]
    wasi.env = [("TO_CONSOLE", "true")]
    wasi.stdout_file = stdout
    wasi.stderr_file = "/dev/null"
    store.set_wasi(wasi)
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    for name, module in libs:
        linker.define_instance(store, name, linker.instantiate(store, module))
    start = linker.instantiate(store, app).exports(store)["_start"]
    code, error = 0, None
    t0 = time.perf_counter_ns()
    try:
        start(store)
    except wasmtime.ExitTrap as exc:
        code = exc.code
    except (wasmtime.Trap, wasmtime.WasmtimeError) as exc:
        error = str(exc)[:500]
    elapsed = time.perf_counter_ns() - t0
    return elapsed, code, error


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tier", required=True, choices=["winch", "cranelift", "pulley"])
    p.add_argument("--app", required=True)
    p.add_argument("--lib", action="append", default=[])
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--stdout", default="/dev/null")
    p.add_argument("--opt-level", choices=["none", "speed"])
    p.add_argument("--serialize")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists; results are never overwritten")

    engine = make_engine(a.tier, a.opt_level)
    libs, lib_info = [], []
    for spec in a.lib:
        name, path = spec.split("=", 1)
        module, ns = compile_module(engine, path)
        libs.append((name, module))
        lib_info.append({"name": name, "path": path, "sha256": sha256(path), "compile_ns": ns})
    app, app_compile_ns = compile_module(engine, a.app)
    if a.serialize:
        with open(a.serialize, "xb") as f:
            f.write(app.serialize())

    argv0 = os.path.basename(a.app)
    gc.disable()
    records = []
    for i in range(a.warmup + a.runs):
        elapsed, code, error = one_run(engine, libs, app, argv0, a.stdout)
        records.append({"ns": elapsed, "exit": code, "error": error, "warmup": i < a.warmup})
        if error:
            break
    gc.enable()

    out = {
        "timer": "wt_time.py", "wasmtime_py": importlib.metadata.version("wasmtime"),
        "tier": a.tier, "opt_level": a.opt_level or "default", "multi_memory": True,
        "app": a.app, "app_sha256": sha256(a.app), "libs": lib_info,
        "app_compile_ns": app_compile_ns, "warmup": a.warmup, "runs": a.runs,
        "run_ns": [r["ns"] for r in records if not r["warmup"]],
        "warmup_ns": [r["ns"] for r in records if r["warmup"]],
        "exit_codes": sorted({r["exit"] for r in records}),
        "errors": [r["error"] for r in records if r["error"]],
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return 1 if out["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())

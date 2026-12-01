"""Run `_start` once under one wasmtime tier and hash every exported memory afterwards.

Engine settings, linking and WASI setup are those of scripts/wt_time.py. With --dump DIR,
each exported memory other than "memory" (the program's own) is also written to
DIR/<export>.bin.gz, for the dense-layout comparison.

Usage: environment/.venv/bin/python scripts/wt_memory.py --tier T --app APP.wasm --out OUT.json
           [--lib NAME=PATH ...] [--stdout FILE] [--dump DIR]
"""
import argparse
import gzip
import hashlib
import importlib.metadata
import json
import os
import sys
import time

import wasmtime
from wasmtime import _ffi as ffi

STRATEGY_WINCH = 2
ARGV0 = "app.wasm"


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def make_engine(tier):
    cfg = wasmtime.Config()
    cfg.wasm_multi_memory = True
    if tier == "winch":
        ffi.wasmtime_config_strategy_set(cfg.ptr(), STRATEGY_WINCH)
    elif tier == "cranelift":
        cfg.strategy = "cranelift"
    else:
        raise SystemExit(f"unknown tier {tier}")
    return wasmtime.Engine(cfg)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tier", required=True, choices=["winch", "cranelift"])
    p.add_argument("--app", required=True)
    p.add_argument("--lib", action="append", default=[])
    p.add_argument("--stdout", default="/dev/null")
    p.add_argument("--dump")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists; results are never overwritten")

    engine = make_engine(a.tier)
    store = wasmtime.Store(engine)
    wasi = wasmtime.WasiConfig()
    # The program copies argv into its own memory, so every module gets the same argv[0].
    wasi.argv = [ARGV0]
    wasi.env = [("TO_CONSOLE", "true")]
    wasi.stdout_file = a.stdout
    wasi.stderr_file = "/dev/null"
    store.set_wasi(wasi)
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    lib_info = []
    for spec in a.lib:
        name, path = spec.split("=", 1)
        linker.define_instance(store, name, linker.instantiate(store, wasmtime.Module.from_file(engine, path)))
        lib_info.append({"name": name, "path": path, "sha256": sha256_file(path)})
    instance = linker.instantiate(store, wasmtime.Module.from_file(engine, a.app))
    exports = instance.exports(store)
    code, error = 0, None
    try:
        exports["_start"](store)
    except wasmtime.ExitTrap as exc:
        code = exc.code
    except (wasmtime.Trap, wasmtime.WasmtimeError) as exc:
        error = str(exc)[:500]

    memories = {}
    for name, item in exports.items():
        if isinstance(item, wasmtime.Memory):
            data = item.read(store, 0, item.data_len(store))
            memories[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            if a.dump and name != "memory":
                os.makedirs(a.dump, exist_ok=True)
                with open(os.path.join(a.dump, f"{name}.bin.gz"), "xb") as raw, \
                        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
                    gz.write(data)
    out = {"tool": "wt_memory.py", "wasmtime_py": importlib.metadata.version("wasmtime"), "tier": a.tier,
           "app": a.app, "app_sha256": sha256_file(a.app), "libs": lib_info, "exit_codes": [code],
           "errors": [error] if error else [], "memories": memories,
           "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    return 1 if error or code != 0 else 0


if __name__ == "__main__":
    sys.exit(main())

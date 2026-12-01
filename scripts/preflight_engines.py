"""Record that each engine tier the study names is really the one that runs.

wasmtime: a module with two memories and a mutable global is compiled and run on
Winch, Cranelift and Pulley through the Python package; the Winch and Cranelift
builds are serialized and disassembled with the CLI of the same release. Winch
code keeps a shadow stack pointer in x28, which Cranelift code does not use.
V8: a one-function module is compiled under each tier flag with --print-wasm-code,
and the compiler V8 names is recorded, including for --wasm-jitless.

Usage: environment/.venv/bin/python scripts/preflight_engines.py <out.json>
"""
import json
import os
import re
import subprocess
import sys

import wasmtime
from wasmtime import _ffi as ffi

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WASMTIME = os.path.join(PKG, "../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime")
NODE = "/opt/homebrew/Cellar/node@24/24.18.0/bin/node"
SCRATCH = os.path.join(PKG, "private/scratch/preflight-engines")
WAT = """(module (memory 1) (memory 1) (global $g (mut i32) (i32.const 0))
  (func (export "f") (result i32)
    (global.set $g (i32.add (global.get $g) (i32.const 1)))
    (i32.store 1 (i32.const 0) (i32.const 7))
    (i32.load 1 (i32.const 0))))"""
V8_SNIPPET = ("const b = new Uint8Array([0,97,115,109,1,0,0,0,1,5,1,96,0,1,127,3,2,1,0,7,5,1,1,102,0,0,10,6,1,4,0,65,7,11]);"
              "console.log('result', new WebAssembly.Instance(new WebAssembly.Module(b), {}).exports.f());")


def engine(tier):
    cfg = wasmtime.Config()
    cfg.wasm_multi_memory = True
    if tier == "winch":
        ffi.wasmtime_config_strategy_set(cfg.ptr(), 2)
    else:
        cfg.strategy = "cranelift"
    if tier == "pulley":
        cfg.target = "pulley64"
    return wasmtime.Engine(cfg)


def main(out_path):
    os.makedirs(SCRATCH, exist_ok=True)
    out = {"wasmtime": {}, "v8": {}}
    for tier in ("winch", "cranelift", "pulley"):
        eng = engine(tier)
        module = wasmtime.Module(eng, WAT)
        store = wasmtime.Store(eng)
        result = wasmtime.Instance(store, module, []).exports(store)["f"](store)
        entry = {"result": result}
        if tier != "pulley":
            path = os.path.join(SCRATCH, f"probe-{tier}.cwasm")
            with open(path, "wb") as f:
                f.write(module.serialize())
            dump = subprocess.run([WASMTIME, "objdump", path], capture_output=True, text=True, check=True).stdout
            insns = [ln for ln in dump.splitlines() if re.match(r"^\s+[a-z][a-z0-9.]*(\s|$)", ln)]
            entry.update({"instructions": len(insns), "uses_x28": any("x28" in ln for ln in insns)})
        out["wasmtime"][tier] = entry
    for label, flags in (("liftoff-only", ["--liftoff-only"]), ("no-liftoff", ["--no-liftoff"]),
                         ("wasm-jitless", ["--wasm-jitless"])):
        proc = subprocess.run([NODE, "--no-wasm-lazy-compilation", *flags, "--print-wasm-code", "-e", V8_SNIPPET],
                              capture_output=True, text=True)
        compilers = re.findall(r"^compiler: (\S+)", proc.stdout, re.M)
        out["v8"][label] = {"returncode": proc.returncode, "compilers": compilers,
                            "printed_result": "result 7" in proc.stdout}
    proc = subprocess.run([NODE, "--jitless", "-e", V8_SNIPPET], capture_output=True, text=True)
    out["v8"]["jitless"] = {"returncode": proc.returncode, "stderr_tail": proc.stderr.strip().splitlines()[-1:]}
    w, c = out["wasmtime"]["winch"], out["wasmtime"]["cranelift"]
    out["checks"] = {
        "all_wasmtime_tiers_return_7": all(e["result"] == 7 for e in out["wasmtime"].values()),
        "winch_code_differs_from_cranelift": w["uses_x28"] and not c["uses_x28"] and w["instructions"] > c["instructions"],
        "liftoff_only_compiles_with_liftoff": out["v8"]["liftoff-only"]["compilers"] == ["Liftoff"],
        "no_liftoff_compiles_with_turbofan": out["v8"]["no-liftoff"]["compilers"] == ["TurboFan"],
        "wasm_jitless_has_no_interpreter_here": out["v8"]["wasm-jitless"]["compilers"] == ["Liftoff"],
    }
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(json.dumps(out, indent=1))
    return 0 if all(out["checks"].values()) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))

"""Mechanism check M2, static form: machine instructions added per probe site, per tier.

For one development program, each module (uninstrumented and the five primary
monitors, --no-report) is compiled by each tier and its machine code counted:
wasmtime modules are serialized by the in-process engine and disassembled with
`wasmtime objdump` of the same version (instruction lines of wasm functions);
V8 modules are compiled eagerly under --print-wasm-code and the "Instructions
(size = N)" of every wasm function are summed (aarch64 instructions are 4 bytes).
Added instructions per probe = (instrumented - uninstrumented) / probe sites, with
the site count taken from the module's own report in a correctness run.

Usage: python3 scripts/m2_codesize.py <program> <correct_run_stdout_dir> <out.json>
"""
import json
import os
import re
import subprocess
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.normpath(os.path.join(PKG, "../../cache"))
WASMTIME = os.path.join(CACHE, "wasmtime-v51.0.0-aarch64-macos/wasmtime")
NODE = "/opt/homebrew/Cellar/node@24/24.18.0/bin/node"
PY = os.path.join(PKG, "environment/.venv/bin/python")
SUITE = os.path.join(PKG, "private/src-clone/artifact/resources/suites/polybench")
MODS = os.path.join(PKG, "private/out/whamm")
SCRATCH = os.path.join(PKG, "private/scratch/m2")
DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]
PRIMARY = ["icount", "imix", "hotness", "basic-blocks", "instr-coverage"]

SERIALIZE = r"""
import sys, wasmtime
from wasmtime import _ffi as ffi
tier, src, dst = sys.argv[1:]
cfg = wasmtime.Config(); cfg.wasm_multi_memory = True
if tier == "winch":
    ffi.wasmtime_config_strategy_set(cfg.ptr(), 2)
else:
    cfg.strategy = "cranelift"
open(dst, "xb").write(wasmtime.Module(wasmtime.Engine(cfg), open(src, "rb").read()).serialize())
"""
COMPILE_ONLY = "new WebAssembly.Module(require('fs').readFileSync(process.argv[1]))"
INSN = re.compile(r"^\s+[a-z][a-z0-9.]*(\s|$)")


def report_sites(stdout_dir, program, monitor):
    path = os.path.join(stdout_dir, program, f"{monitor}-report.txt")
    with open(path) as f:
        lines = [ln for ln in f if ln.strip() and not ln.startswith(("=", "id, id_type"))]
    return len(lines)


def wasmtime_count(tier, module, tag):
    cwasm = os.path.join(SCRATCH, f"{tag}-{tier}.cwasm")
    subprocess.run([PY, "-c", SERIALIZE, tier, module, cwasm], check=True)
    dump = subprocess.run([WASMTIME, "objdump", "--funcs", "wasm", cwasm], check=True,
                          capture_output=True, text=True).stdout
    return sum(1 for ln in dump.splitlines() if INSN.match(ln) and "trap:" not in ln)


def v8_count(tier, module):
    flag = "--liftoff-only" if tier == "liftoff" else "--no-liftoff"
    out = subprocess.run([NODE, "--no-wasm-lazy-compilation", flag, "--print-wasm-code", "-e", COMPILE_ONLY, module],
                         check=True, capture_output=True, text=True).stdout
    total, kind = 0, None
    for ln in out.splitlines():
        if ln.startswith("kind:"):
            kind = ln.split(":", 1)[1].strip()
        m = re.match(r"Instructions \(size = (\d+)\)", ln)
        if m and kind == "wasm function":
            total += int(m.group(1)) // 4
    return total


def main(program, stdout_dir, out_path):
    if program not in DEV:
        sys.exit(f"{program} is not in the development slice")
    os.makedirs(SCRATCH, exist_ok=True)
    tiers = ["winch", "cranelift", "liftoff", "turbofan"]
    modules = {"base": os.path.join(SUITE, f"{program}.wasm")}
    modules.update({m: os.path.join(MODS, m, f"{program}-noreport.wasm") for m in PRIMARY})
    counts = {}
    for name, path in modules.items():
        for tier in tiers:
            counts[(name, tier)] = (wasmtime_count(tier, path, f"{program}-{name}") if tier in ("winch", "cranelift")
                                    else v8_count(tier, path))
    sites = {m: report_sites(stdout_dir, program, m) for m in ("hotness", "basic-blocks", "instr-coverage")}
    sites["icount"] = sites["imix"] = sites["hotness"]
    out = {"label": "actual local execution, static code size, development slice", "program": program,
           "probe_sites": sites, "instructions": {f"{n}/{t}": c for (n, t), c in counts.items()}, "per_probe": {}}
    for m in PRIMARY:
        out["per_probe"][m] = {t: (counts[(m, t)] - counts[("base", t)]) / sites[m] for t in tiers}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    for m in PRIMARY:
        print(m, sites[m], {t: round(v, 2) for t, v in out["per_probe"][m].items()})
    print("base", {t: counts[("base", t)] for t in tiers})


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])

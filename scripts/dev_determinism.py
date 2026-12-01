"""Instrument one development program again and compare each module's sha256 with the stage-5 build.

The rerun tolerance needs Whamm's output to be identical for identical inputs. Modules go
to private/scratch/<name>/, because the Whamm commit used has no license.

Usage: python3 scripts/dev_determinism.py <program> <scratch_name> <out.json>
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocol_common as pc  # noqa: E402

WHAMM = "private/src-clone/whamm/target/release/whamm"
DSL = f"{pc.ART}/resources/monitors/whamm/dsl"


def main(program, scratch_name, out_path):
    os.chdir(pc.PKG)
    if program not in pc.cohort("dev", pc.sorted_programs()):
        sys.exit(f"{program} is not in the development slice")
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    scratch = os.path.join("private/scratch", scratch_name)
    os.makedirs(scratch)
    recorded = pc.recorded_module_hashes(pc.PKG, "dev")
    rows = []
    for mon in pc.MONITORS:
        for kind in ("report", "noreport"):
            out = os.path.join(scratch, f"{mon}-{kind}.wasm")
            cmd = [WHAMM, "instr", "--core-lib", f"{pc.UTILS}/whamm_core.wasm", "--script", f"{DSL}/{mon}.mm",
                   "--app", f"{pc.SUITE}/{program}.wasm"]
            if mon in pc.USER_LIBS:
                name, fname = pc.USER_LIBS[mon]
                cmd += ["--user-libs", f"{name}={pc.UTILS}/{fname}"]
            cmd += (["--no-report"] if kind == "noreport" else []) + ["-o", out]
            rc = subprocess.run(cmd, capture_output=True).returncode
            first = recorded.get(pc.module_path(program, f"{mon}-{kind}"))
            again = pc.sha256(out) if rc == 0 and os.path.exists(out) else None
            rows.append({"monitor": mon, "kind": kind, "returncode": rc, "stage5_sha256": first, "again_sha256": again,
                         "identical": first is not None and first == again})
    result = {"label": "actual local execution, development slice", "program": program, "whamm_sha256": pc.sha256(WHAMM),
              "modules": rows, "identical": sum(r["identical"] for r in rows), "total": len(rows)}
    with open(out_path, "x") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    print(f"{result['identical']} of {result['total']} modules identical to the stage-5 build")
    return 0 if result["identical"] == result["total"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

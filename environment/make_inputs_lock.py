"""Write environment/inputs.lock.json: sha256 of every input the sealed runs read.

Artifact files must match the hashes recorded at the reading stage (READ_COVERAGE.json);
tool binaries must match the hashes recorded in FEASIBILITY.md. The lock is never replaced.

Usage: python3 environment/make_inputs_lock.py
"""
import hashlib
import json
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "private/src-clone/artifact"
PROGRAMS_DIR = "resources/suites/polybench"
MONITORS = ["icount", "imix", "hotness", "instr-coverage", "basic-blocks", "branches", "cache-sim",
            "call-graph", "loop-tracer"]
LIBS = ["whamm_core.wasm", "cache.wasm", "tracer.wasm"]
TOOLS = {
    "private/src-clone/whamm/target/release/whamm": "840591e31e00d145ddeaddd7f6fa27602f6d5a01dedb8d94c021df5e393a8f42",
    "/opt/homebrew/Cellar/node@24/24.18.0/bin/node": "72c18e2eeda260f67a5b2b66e96fa9b5ad82864676ebb54925695d87120cae3f",
    "/opt/homebrew/Cellar/python@3.14/3.14.6/Frameworks/Python.framework/Versions/3.14/bin/python3.14":
        "4f00ea2ad53d62437a6a3946b73c73614a97e8accdc5b96dc095ea1a0d9c6a56",
    "environment/.venv/lib/python3.14/site-packages/wasmtime/darwin-aarch64/_libwasmtime.dylib":
        "630a2ffb03cd3b07b9a7f0056b338c08d588e5afc4fdf91cee6ee61fd4a33aa7",
}
WASM_TOOLS = "../../cache/wasm-tools-1.263.0-aarch64-macos/wasm-tools"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def main():
    os.chdir(PKG)
    out = "environment/inputs.lock.json"
    if os.path.exists(out):
        sys.exit(f"{out} exists; the lock is never replaced")
    with open("READ_COVERAGE.json") as f:
        recorded = json.load(f)["inputs_sha256"]
    with open(os.path.join(ART, PROGRAMS_DIR, "sorted.txt")) as f:
        programs = [line.strip() for line in f if line.strip()]
    wanted = [f"{PROGRAMS_DIR}/{p}.wasm" for p in programs] + [f"{PROGRAMS_DIR}/sorted.txt"]
    wanted += [f"resources/monitors/whamm/utils/{lib}" for lib in LIBS]
    wanted += [f"resources/monitors/whamm/dsl/{m}.mm" for m in MONITORS]
    files, problems = {}, []
    for rel in wanted:
        path = f"{ART}/{rel}"
        digest = sha256(path)
        if recorded.get(rel) != digest:
            problems.append(f"{rel} does not match READ_COVERAGE.json")
        files[path] = digest
    for path, digest in TOOLS.items():
        if sha256(path) != digest:
            problems.append(f"{path} does not match FEASIBILITY.md")
        files[path] = digest
    files[WASM_TOOLS] = sha256(WASM_TOOLS)
    if problems:
        sys.exit("; ".join(problems))
    with open(out, "x") as f:
        json.dump({"note": "sha256 of every input the sealed runs read; checked by scripts/protocol_common.py",
                   "artifact_commit": "e393f5eb6d8292f9291b650c6c8094c987f09eda",
                   "whamm_commit": "f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b", "files": files}, f, indent=1)
        f.write("\n")
    print(f"{len(files)} inputs locked")


if __name__ == "__main__":
    main()

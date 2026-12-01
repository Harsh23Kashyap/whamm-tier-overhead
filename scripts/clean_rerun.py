#!/usr/bin/env python3
"""Clean rerun of the sealed evaluation commands (PROTOCOL.md, Rerun tolerance).

prepare  builds a fresh copy of the package in private/<name>/projects/<slug>/ holding only the
         sealed files and results/freeze.json; copies the Whamm binary, the artifact inputs and
         wasm-tools from their locked paths and checks each against environment/inputs.lock.json
         (nothing is rebuilt); and creates a new virtual environment from environment/uv.lock with
         uv's cache disabled.
run      checks the copy's seal and locked inputs, runs the unit tests, then the Commands section
         of PROTOCOL.md inside the copy, in order, with a clean environment. The build and analysis
         steps run inside scripts/receipt.py, and Whamm and wasm-tools also run under the
         network-deny sandbox. Meant to be started once through prt heavy, so the whole chain holds
         the heavy lock.

Nothing outside private/<name>/ is written, and an existing private/<name>/ is never reused.

Usage: python3 scripts/clean_rerun.py prepare <name>
       python3 scripts/clean_rerun.py run <name>
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = os.path.basename(PKG)
PYTHON = "/opt/homebrew/Cellar/python@3.14/3.14.6/Frameworks/Python.framework/Versions/3.14/bin/python3.14"
VENV_LIB = "environment/.venv/lib/python3.14/site-packages/wasmtime/darwin-aarch64/_libwasmtime.dylib"
SANDBOX = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
STEP_ENV = {"PATH": "/opt/homebrew/bin:/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}
MONITORS = "icount,imix,hotness,instr-coverage,basic-blocks,branches,cache-sim,call-graph,loop-tracer"

# PROTOCOL.md, Commands, in order. eval_run.py sandboxes each cell itself, so it is not wrapped again.
STEPS = [
    ("instrument-eval", True, True, "results/extension/instrument-eval.json",
     ["scripts/instrument.py", "results/extension/instrument-eval.json", "--cohort", "eval", "--monitors", MONITORS]),
    ("controls-eval", True, True, "results/extension/controls-eval.json",
     ["scripts/minprobe.py", "batch", "--cohort", "eval", "--log", "results/extension/controls-eval.json"]),
    ("eval-correct-1", False, False, "results/extension/eval-correct-1/summary.json",
     ["scripts/eval_run.py", "eval-correct", "results/extension/eval-correct-1"]),
    ("eval-memory-1", False, False, "results/extension/eval-memory-1/summary.json",
     ["scripts/eval_run.py", "eval-memory", "results/extension/eval-memory-1"]),
    ("eval-time-1", False, False, "results/extension/eval-time-1/summary.json",
     ["scripts/eval_run.py", "eval-time", "results/extension/eval-time-1"]),
    ("analyze-correct", True, False, "results/extension/correct.json",
     ["scripts/eval_analyze.py", "correct", "eval", "results/extension/eval-correct-1", "results/extension/eval-memory-1",
      "results/extension/correct.json"]),
    ("analyze-endpoints", True, False, "results/extension/analysis.json",
     ["scripts/eval_analyze.py", "endpoints", "eval", "results/extension/eval-time-1", "results/extension/correct.json",
      "results/extension/analysis.json"]),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def stamp():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def paths(name):
    base = os.path.join(PKG, "private", name)
    return base, os.path.join(base, "projects", SLUG)


def copy_checked(src, dst, digest):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        sys.exit(f"{os.path.relpath(dst, PKG)} exists")
    shutil.copy2(src, dst)
    if sha256(dst) != digest:
        sys.exit(f"copy of {os.path.relpath(src, PKG)} does not match its locked sha256")


def prepare(name):
    base, copy = paths(name)
    if os.path.exists(base):
        sys.exit(f"private/{name} exists; a new rerun needs a new name")
    seal = json.load(open(os.path.join(PKG, "results/freeze.json")))
    lock = json.load(open(os.path.join(PKG, "environment/inputs.lock.json")))
    os.makedirs(copy)
    record = {"name": name, "started_at": stamp(), "copy": os.path.relpath(copy, PKG), "sealed": {}, "inputs": {}}
    for rel, digest in sorted(seal["files"].items()):
        copy_checked(os.path.join(PKG, rel), os.path.join(copy, rel), digest)
        record["sealed"][rel] = digest
    copy_checked(os.path.join(PKG, "results/freeze.json"), os.path.join(copy, "results/freeze.json"),
                 sha256(os.path.join(PKG, "results/freeze.json")))
    for rel, digest in sorted(lock["files"].items()):
        if os.path.isabs(rel):
            if sha256(rel) != digest:
                sys.exit(f"{rel} does not match its locked sha256")
            record["inputs"][rel] = "checked in place (absolute path)"
        elif rel == VENV_LIB:
            record["inputs"][rel] = "from the new virtual environment"
        else:
            copy_checked(os.path.normpath(os.path.join(PKG, rel)), os.path.normpath(os.path.join(copy, rel)), digest)
            record["inputs"][rel] = "copied and checked"
    home = os.path.join(base, "home")
    os.makedirs(home)
    env = {"PATH": "/opt/homebrew/bin:/usr/bin:/bin", "HOME": home, "LANG": "C", "UV_NO_CACHE": "1",
           "UV_NO_CONFIG": "1", "UV_PYTHON_DOWNLOADS": "never", "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = ["uv", "sync", "--frozen", "--no-build", "--no-cache", "--python", PYTHON]
    proc = subprocess.run(cmd, cwd=os.path.join(copy, "environment"), env=env, capture_output=True, text=True)
    uv_version = subprocess.run(["uv", "--version"], capture_output=True, text=True, env=env).stdout.strip()
    record["venv"] = {"cmd": cmd, "cwd": "environment", "env": {k: ("<rerun>/home" if k == "HOME" else v) for k, v in env.items()},
                      "returncode": proc.returncode, "output": (proc.stdout + proc.stderr)[-2000:], "uv": uv_version}
    lib = os.path.join(copy, VENV_LIB)
    record["venv"]["dylib_matches_lock"] = os.path.exists(lib) and sha256(lib) == lock["files"][VENV_LIB]
    probe = subprocess.run([os.path.join(copy, "environment/.venv/bin/python"), "-c",
                            "import importlib.metadata as m, sys; print(m.version('wasmtime'), sys.version.split()[0])"],
                           capture_output=True, text=True, env=STEP_ENV)
    record["venv"]["wasmtime_and_python"] = probe.stdout.strip()
    record["venv"]["home_left_empty"] = not os.listdir(home)
    record["finished_at"] = stamp()
    with open(os.path.join(base, "prepare.json"), "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    ok = proc.returncode == 0 and record["venv"]["dylib_matches_lock"]
    print(json.dumps({k: record["venv"][k] for k in ("returncode", "uv", "dylib_matches_lock", "wasmtime_and_python", "home_left_empty")}))
    print(f"prepared {os.path.relpath(copy, PKG)}: {len(record['sealed'])} sealed files, {len(record['inputs'])} inputs; ok={ok}")
    return 0 if ok else 1


def seal_and_inputs(copy):
    seal = json.load(open(os.path.join(copy, "results/freeze.json")))
    lock = json.load(open(os.path.join(copy, "environment/inputs.lock.json")))
    bad = [rel for rel, d in seal["files"].items() if not os.path.exists(os.path.join(copy, rel)) or sha256(os.path.join(copy, rel)) != d]
    for rel, d in lock["files"].items():
        path = rel if os.path.isabs(rel) else os.path.normpath(os.path.join(copy, rel))
        if not os.path.exists(path) or sha256(path) != d:
            bad.append(rel)
    return bad


def load_line():
    out = subprocess.run(["/usr/sbin/sysctl", "-n", "vm.loadavg"], capture_output=True, text=True).stdout.strip()
    return out.strip("{} ")


def run(name):
    base, copy = paths(name)
    if not os.path.exists(os.path.join(base, "prepare.json")):
        sys.exit(f"private/{name} is not prepared")
    if os.path.exists(os.path.join(copy, "results/extension")):
        sys.exit("the copy already has results/extension; a new rerun needs a new name")
    record = {"name": name, "started_at": stamp(), "steps": []}
    bad = seal_and_inputs(copy)
    record["seal_and_inputs_before"] = bad
    if bad:
        sys.exit(f"refusing to run: {bad}")
    os.makedirs(os.path.join(copy, "results/extension"))
    os.makedirs(os.path.join(base, "logs"))
    with open(os.path.join(base, "logs", "unittest.log"), "x") as log:
        proc = subprocess.run(["environment/.venv/bin/python", "-m", "unittest", "discover", "-s", "tests"],
                              cwd=copy, env=STEP_ENV, stdout=log, stderr=subprocess.STDOUT)
    record["unit_tests_returncode"] = proc.returncode
    print(f"unit tests exit={proc.returncode}", flush=True)
    if proc.returncode != 0:
        record["stopped_after"] = "unit tests"
    for step, receipt, sandbox, output, args in ([] if proc.returncode else STEPS):
        cmd = [PYTHON, *args]
        if sandbox:
            cmd = SANDBOX + cmd
        if receipt:
            cmd = [PYTHON, "scripts/receipt.py", f"results/extension/receipts/{step}.json.gz", "--cwd", ".", "--", *cmd]
        log_path = os.path.join(copy, "results/extension", f"{step}.log")
        t0 = time.time()
        with open(log_path, "x") as log:
            log.write(f"start {stamp()} load averages: {load_line()}\n")
            log.flush()
            proc = subprocess.run(cmd, cwd=copy, env=STEP_ENV, stdout=log, stderr=subprocess.STDOUT)
            log.write(f"{step} exit={proc.returncode} {stamp()} load averages: {load_line()}\n")
        entry = {"step": step, "cmd": cmd, "returncode": proc.returncode, "seconds": round(time.time() - t0, 1),
                 "log": f"results/extension/{step}.log"}
        record["steps"].append(entry)
        print(f"{step} exit={proc.returncode} {entry['seconds']} s", flush=True)
        if not os.path.exists(os.path.join(copy, output)):
            record["stopped_after"] = step
            break
    record["seal_and_inputs_after"] = seal_and_inputs(copy)
    record["finished_at"] = stamp()
    with open(os.path.join(base, "run.json"), "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    return 0 if record["unit_tests_returncode"] == 0 and all(s["returncode"] == 0 for s in record["steps"]) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("prepare", "run"):
        sys.exit(__doc__)
    sys.exit(prepare(sys.argv[2]) if sys.argv[1] == "prepare" else run(sys.argv[2]))

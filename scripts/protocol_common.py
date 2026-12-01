"""Constants and helpers shared by the sealed runner, the control builder and the analysis.

Every number here is fixed by PROTOCOL.md. Paths are package-relative so that outputs carry
no absolute local path.
"""
import hashlib
import json
import os
import statistics
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLKIT = os.path.normpath(os.path.join(PKG, "..", "..", "toolkit"))
ART = "private/src-clone/artifact"
SUITE = f"{ART}/resources/suites/polybench"
UTILS = f"{ART}/resources/monitors/whamm/utils"
SORTED = f"{SUITE}/sorted.txt"
WHAMM_OUT = "private/out/whamm"
CONTROL_OUT = "private/out/control"
SEAL = "results/freeze.json"
INPUTS_LOCK = "environment/inputs.lock.json"
WASM_TOOLS = "../../cache/wasm-tools-1.263.0-aarch64-macos/wasm-tools"
PY = "environment/.venv/bin/python"
NODE = "/opt/homebrew/Cellar/node@24/24.18.0/bin/node"

DEV_POSITIONS = (3, 9, 15, 21, 27)
PROGRAM_COUNT = 29
SEED = 20261201

PRIMARY = ["icount", "imix", "hotness", "instr-coverage"]
GLOBAL_CLASS = ["icount", "imix"]
PER_SITE_CLASS = ["hotness", "instr-coverage"]
SECONDARY = ["basic-blocks", "branches", "cache-sim", "call-graph", "loop-tracer"]
MONITORS = PRIMARY + SECONDARY
PER_SITE = ["hotness", "instr-coverage", "basic-blocks"]
CONTROLS = [f"{m}-min" for m in PER_SITE] + ["hotness-dense"]
CHECK_EXPORTS = [f"{m}-x" for m in PER_SITE] + [f"{m}-min-x" for m in PER_SITE] + ["hotness-dense-x"]
USER_LIBS = {"cache-sim": ("cache", "cache.wasm"), "loop-tracer": ("tracer", "tracer.wasm")}
ENGINES = {"wasmtime": ("winch", "cranelift"), "v8": ("liftoff", "turbofan")}
TIERS = ["winch", "cranelift", "liftoff", "turbofan"]
BASES = ["base", "base-mid", "base-post"]

WARMUP = 3
RUNS = 7
SPREAD_LIMIT = 0.05
RO_FLOOR = 1.25
G_FLOOR = 1.05
MARGIN = 1.25
ALPHA = 0.05
RESAMPLES = 10000
MIN_USABLE = 15
MIN_DISCORDANT = 10
MAX_OPT_FREE = 2
CELL_TIMEOUT = 1800


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def sorted_programs(pkg=PKG):
    with open(os.path.join(pkg, SORTED)) as f:
        return [line.strip() for line in f if line.strip()]


def cohort(name, order):
    """Development slice: positions 3, 9, 15, 21, 27 of sorted.txt. Evaluation cohort: the other 24."""
    if len(order) != PROGRAM_COUNT or len(set(order)) != PROGRAM_COUNT:
        raise ValueError(f"sorted.txt must list {PROGRAM_COUNT} distinct programs")
    dev = [order[p - 1] for p in DEV_POSITIONS]
    if name == "dev":
        return dev
    if name == "eval":
        return [p for p in order if p not in dev]
    raise ValueError(f"unknown cohort {name}")


def robust_spread(xs):
    m = statistics.median(xs)
    return 1.4826 * statistics.median([abs(x - m) for x in xs]) / m


def split_variant(variant):
    """'hotness-min-noreport' gives ('hotness-min', 'noreport'); a base variant gives (name, None)."""
    if variant in BASES:
        return variant, None
    key, kind = variant.rsplit("-", 1)
    if kind not in ("report", "noreport"):
        raise ValueError(f"bad variant {variant}")
    return key, kind


def base_monitor(key):
    for suffix in ("-min-x", "-dense-x", "-min", "-dense", "-x"):
        if key.endswith(suffix):
            return key[: -len(suffix)]
    return key


def module_path(program, variant):
    key, kind = split_variant(variant)
    if kind is None:
        return f"{SUITE}/{program}.wasm"
    root = WHAMM_OUT if key in MONITORS else CONTROL_OUT
    return f"{root}/{key}/{program}-{kind}.wasm"


def libraries(variant):
    key, kind = split_variant(variant)
    if kind is None:
        return []
    libs = [("whamm_core", f"{UTILS}/whamm_core.wasm")]
    mon = base_monitor(key)
    if mon in USER_LIBS:
        name, fname = USER_LIBS[mon]
        libs.append((name, f"{UTILS}/{fname}"))
    return libs


def plan_variants(kind):
    if kind == "correct":
        return [f"{m}-report" for m in MONITORS] + [f"{m}-min-report" for m in PER_SITE]
    if kind == "memory":
        return [f"{k}-noreport" for k in MONITORS + CONTROLS + CHECK_EXPORTS]
    if kind == "time":
        return [f"{k}-noreport" for k in MONITORS + CONTROLS]
    raise ValueError(f"unknown plan kind {kind}")


def _check_seal_local(pkg, seal_path=SEAL):
    with open(os.path.join(pkg, seal_path)) as f:
        record = json.load(f)
    changed = []
    for rel, digest in record["files"].items():
        path = os.path.join(pkg, rel)
        if not os.path.exists(path):
            changed.append(f"missing: {rel}")
        elif sha256(path) != digest:
            changed.append(f"changed: {rel}")
    return changed


def _toolkit_check_seal():
    if os.path.isdir(os.path.join(TOOLKIT, "prt")):
        sys.path.insert(0, TOOLKIT)
        try:
            from prt.integrity import check_seal
            return check_seal
        except ImportError:
            return None
        finally:
            sys.path.remove(TOOLKIT)
    return None


CHECK_SEAL = _toolkit_check_seal() or _check_seal_local


def seal_problems(pkg=PKG):
    """Empty when results/freeze.json exists, covers PROTOCOL.md and every sealed file is unchanged."""
    path = os.path.join(pkg, SEAL)
    if not os.path.exists(path):
        return [f"no seal at {SEAL}"]
    with open(path) as f:
        if "PROTOCOL.md" not in json.load(f).get("files", {}):
            return ["the seal does not cover PROTOCOL.md"]
    return CHECK_SEAL(pkg)


def input_problems(pkg=PKG):
    with open(os.path.join(pkg, INPUTS_LOCK)) as f:
        lock = json.load(f)
    problems = []
    for rel, digest in lock["files"].items():
        path = rel if os.path.isabs(rel) else os.path.join(pkg, rel)
        if not os.path.exists(path):
            problems.append(f"missing: {rel}")
        elif sha256(path) != digest:
            problems.append(f"changed: {rel}")
    return problems


def build_logs(cohort_name):
    if cohort_name == "dev":
        return ["results/preflight/instrument-dev.json", "results/dev/controls-dev.json"]
    return ["results/extension/instrument-eval.json", "results/extension/controls-eval.json"]


def recorded_module_hashes(pkg, cohort_name):
    """sha256 of every module the build logs of a cohort record as built."""
    hashes = {}
    for rel in build_logs(cohort_name):
        path = os.path.join(pkg, rel)
        if not os.path.exists(path):
            continue
        with open(path) as f:
            log = json.load(f)
        for rec in log["records"]:
            if rec.get("returncode") == 0 and rec.get("output") and rec.get("sha256"):
                hashes[rec["output"]] = rec["sha256"]
    return hashes

#!/usr/bin/env python3
"""Separate validation of the stage 9 extension run.

Written from PROTOCOL.md (Validation scope), the raw run outputs and the paper's
relative-overhead definition, RO = T_instrumented / T_uninstrumented. It imports
nothing from scripts/, draws its own bootstrap streams, recomputes every sealed
result and then compares results/extension/correct.json and analysis.json with
the recomputation. Planted corruptions are applied in memory on top of the real
files, so no first output is touched.

    python3 validate/validate_extension.py
    python3 validate/validate_extension.py --root <package copy> --out <file> --no-corruption
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import random
import statistics
import struct
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TIERS = ("winch", "cranelift", "liftoff", "turbofan")
ENGINES = {"wasmtime": ("winch", "cranelift"), "v8": ("liftoff", "turbofan")}
MONITORS = ("icount", "imix", "hotness", "instr-coverage", "basic-blocks", "branches", "cache-sim", "call-graph", "loop-tracer")
PRIMARY = ("icount", "imix", "hotness", "instr-coverage")
SITE = ("hotness", "instr-coverage", "basic-blocks")
CONTROLS = ("hotness-min", "instr-coverage-min", "basic-blocks-min", "hotness-dense")
BASES = ("base", "base-mid", "base-post")
TIME_MODULES = [m + "-noreport" for m in MONITORS + CONTROLS]
CORRECT_MODULES = [m + "-report" for m in MONITORS + CONTROLS[:3]]
MEMORY_MODULES = TIME_MODULES + [m + "-x-noreport" for m in SITE + CONTROLS]

PROTOCOL_EVAL = ["jacobi-1d", "trisolv", "durbin", "bicg", "mvt", "atax", "gemver", "doitgen", "syrk", "covariance",
                 "correlation", "symm", "gemm", "2mm", "gramschmidt", "nussinov", "3mm", "fdtd-2d", "jacobi-2d",
                 "seidel-2d", "heat-3d", "cholesky", "ludcmp", "floyd-warshall"]
PROTOCOL_DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]
DEV_POSITIONS = (3, 9, 15, 21, 27)

WARMUP, TIMED = 3, 7
SPREAD_LIMIT = 0.05
RO_FLOOR, G_FLOOR = 1.25, 1.05
MARGIN = 1.25
LOG_MARGIN = math.log(MARGIN)
ALPHA = 0.05
RESAMPLES = 10000
MIN_USABLE, MIN_DISCORDANT, MAX_OPT_FREE = 15, 10, 2
DRIFT_LIMIT = 1.10
APPROACH_LIMIT = 1.10
FAILURE_SHARE = 0.25
BUDGET_S = 4 * 3600
CI_LOG_TOL = 0.03

ART = "private/src-clone/artifact/resources"
SUITE = f"{ART}/suites/polybench"
SORTED_TXT = f"{SUITE}/sorted.txt"
SORTED_SHA256 = "07ec598ce97126693556d7cf4f7b35ce50a9f986553762f0184ce78e53af3c03"
WHAMM = "private/src-clone/whamm/target/release/whamm"
CORE_LIB = f"{ART}/monitors/whamm/utils/whamm_core.wasm"
USER_LIBS = {"cache-sim": ("cache", f"{ART}/monitors/whamm/utils/cache.wasm"),
             "loop-tracer": ("tracer", f"{ART}/monitors/whamm/utils/tracer.wasm")}
SANDBOX = "(version 1)(allow default)(deny network*)"
CELL_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/var/empty", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1"}
NODE_VERSION, V8_VERSION, WASMTIME_PY = "v24.18.0", "13.6.233.17-node.50", "51.0.0"
V8_TIER_FLAG = {"liftoff": "--liftoff-only", "turbofan": "--no-liftoff"}

RUNS = {
    "correct": {"dir": "results/extension/eval-correct-1", "plan": "eval-correct", "modules": CORRECT_MODULES, "warmup": 0, "runs": 1},
    "memory": {"dir": "results/extension/eval-memory-1", "plan": "eval-memory", "modules": MEMORY_MODULES, "warmup": 0, "runs": 1},
    "time": {"dir": "results/extension/eval-time-1", "plan": "eval-time", "modules": TIME_MODULES, "warmup": WARMUP, "runs": TIMED},
}
ANALYSIS = "results/extension/analysis.json"
CORRECT = "results/extension/correct.json"
INSTRUMENT_LOG = "results/extension/instrument-eval.json"
CONTROLS_LOG = "results/extension/controls-eval.json"


class Tree:
    """Read-only view of a package. `overlay` maps a relative path to replacement bytes, or to None for a removed file."""

    def __init__(self, root, overlay=None, shared=None):
        self.root = root
        self.overlay = overlay or {}
        self.shared = shared if shared is not None else {}

    def path(self, rel):
        return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(self.root, rel))

    def exists(self, rel):
        if rel in self.overlay:
            return self.overlay[rel] is not None
        return os.path.isfile(self.path(rel))

    def read(self, rel):
        if rel in self.overlay:
            if self.overlay[rel] is None:
                raise FileNotFoundError(rel)
            return self.overlay[rel]
        with open(self.path(rel), "rb") as f:
            return f.read()

    def json(self, rel):
        return json.loads(self.read(rel))

    def sha(self, rel):
        if rel in self.overlay:
            return hashlib.sha256(self.read(rel)).hexdigest()
        key = self.path(rel)
        if key not in self.shared:
            h = hashlib.sha256()
            with open(key, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            self.shared[key] = h.hexdigest()
        return self.shared[key]

    def size(self, rel):
        if rel in self.overlay:
            return len(self.read(rel))
        return os.path.getsize(self.path(rel))

    def gunzip_digest(self, rel):
        """(length, sha256, bytes) of a gzip file's content; bytes are kept only for overlay files and probe memories."""
        if rel in self.overlay:
            data = gzip.decompress(self.read(rel))
            return len(data), hashlib.sha256(data).hexdigest(), data
        key = ("gunzip", self.path(rel))
        if key not in self.shared:
            data = gzip.decompress(self.read(rel))
            self.shared[key] = (len(data), hashlib.sha256(data).hexdigest(), data)
        return self.shared[key]

    def listdir(self, rel):
        full = self.path(rel)
        names = set(os.listdir(full)) if os.path.isdir(full) else set()
        prefix = rel.rstrip("/") + "/"
        for key, value in self.overlay.items():
            if key.startswith(prefix) and "/" not in key[len(prefix):]:
                (names.discard if value is None else names.add)(key[len(prefix):])
        return sorted(n for n in names if n != ".DS_Store")


class Report:
    def __init__(self):
        self.checks = []
        self.notes = []

    def check(self, name, ok, detail=""):
        self.checks.append({"name": name, "ok": bool(ok), "detail": detail})
        return ok

    @property
    def passed(self):
        return bool(self.checks) and all(c["ok"] for c in self.checks)


def listed(items, limit=6):
    items = [str(i) for i in items]
    if not items:
        return "none"
    more = f" and {len(items) - limit} more" if len(items) > limit else ""
    return "; ".join(items[:limit]) + more


def close(a, b, rel=1e-9, absolute=1e-12):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= max(absolute, rel * max(abs(a), abs(b)))


def mean(xs):
    return math.fsum(xs) / len(xs)


def gmean(xs):
    return math.exp(mean([math.log(x) for x in xs]))


def robust_spread(runs):
    med = statistics.median(runs)
    return 1.4826 * statistics.median([abs(x - med) for x in runs]) / med


# Statistics: bootstrap, Holm, exact sign test, Student t.

def stream(label):
    seed = int.from_bytes(hashlib.sha256(f"independent validator 2026-12-01 {label}".encode()).digest()[:8], "big")
    return random.Random(seed)


def bootstrap(xs, label, resamples):
    n = len(xs)
    rng = stream(label)
    draws = sorted(math.fsum(rng.choices(xs, k=n)) / n for _ in range(resamples))
    lo, hi = draws[int(0.025 * resamples)], draws[int(0.975 * resamples) - 1]
    below = sum(1 for d in draws if d <= 0)
    above = sum(1 for d in draws if d >= 0)
    low_tail = sum(1 for d in draws if d <= -LOG_MARGIN)
    high_tail = sum(1 for d in draws if d >= LOG_MARGIN)
    return {"ci_log": [lo, hi], "ci": [math.exp(lo), math.exp(hi)],
            "p_dir": min(1.0, 2 * (min(below, above) + 1) / (resamples + 1)),
            "p_eq": max(low_tail + 1, high_tail + 1) / (resamples + 1),
            "sd_log": statistics.stdev(draws), "xs": list(xs), "label": label}


PRECISE_RESAMPLES = 400000


def within_monte_carlo(theirs, boot, kind, multiplier):
    """Rule fixed before the first comparison: when a test decision differs, the producer's p-value must still be a
    plausible 10,000-resample estimate. A 400,000-resample run of this validator gives the reference p; the producer's
    value counts as Monte Carlo noise when it lies within 3 standard errors of it, and as a real difference otherwise."""
    precise = bootstrap(boot["xs"], boot["label"] + "/precise", PRECISE_RESAMPLES)
    p_true = precise["p_dir"] if kind == "dir" else precise["p_eq"]
    q = min(0.5, p_true / 2) if kind == "dir" else min(1.0, p_true)
    se = (2 if kind == "dir" else 1) * math.sqrt(max(q * (1 - q), 1e-12) / RESAMPLES) * multiplier
    return abs(theirs - min(1.0, multiplier * p_true)) <= 3 * se, p_true


def holm(ps):
    order = sorted(ps, key=lambda k: ps[k])
    out, running = {}, 0.0
    for i, key in enumerate(order):
        running = max(running, min(1.0, (len(order) - i) * ps[key]))
        out[key] = running
    return out


def holm_multiplier(ps):
    order = sorted(ps, key=lambda k: ps[k])
    return {key: len(order) - i for i, key in enumerate(order)}


def sign_test(a, b):
    n = a + b
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _betacf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 / ((1 + aa * d) if abs(1 + aa * d) > tiny else tiny)
        c = (1 + aa / c) if abs(1 + aa / c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 / ((1 + aa * d) if abs(1 + aa * d) > tiny else tiny)
        c = (1 + aa / c) if abs(1 + aa / c) > tiny else tiny
        h *= d * c
        if abs(d * c - 1) < 1e-16:
            break
    return h


def betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_upper(t, df):
    """P(T >= t) for Student t with df degrees of freedom."""
    tail = 0.5 * betai(df / 2, 0.5, df / (df + t * t))
    return tail if t >= 0 else 1 - tail


def t_quantile(q, df):
    lo, hi = -200.0, 200.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if 1 - t_upper(mid, df) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def t_summary(xs):
    n = len(xs)
    m, sd = mean(xs), statistics.stdev(xs)
    se, df = sd / math.sqrt(n), n - 1
    t = m / se
    q975, q95 = t_quantile(0.975, df), t_quantile(0.95, df)
    return {"mean_log": m, "sd_log": sd, "se_log": se, "df": df,
            "ci95_log": [m - q975 * se, m + q975 * se], "ci90_log": [m - q95 * se, m + q95 * se],
            "p_dir": min(1.0, betai(df / 2, 0.5, df / (df + t * t))),
            "p_eq": max(t_upper((m + LOG_MARGIN) / se, df), 1 - t_upper((m - LOG_MARGIN) / se, df))}


# Raw outputs.

def module_path(program, variant):
    if variant in BASES:
        return f"{SUITE}/{program}.wasm"
    name, mode = variant.rsplit("-", 1)
    if name in MONITORS:
        return f"private/out/whamm/{name}/{program}-{mode}.wasm"
    return f"private/out/control/{name}/{program}-{mode}.wasm"


def source_monitor(variant):
    if variant in BASES:
        return None
    name = variant.rsplit("-", 1)[0]
    for suffix in ("-min-x", "-dense-x", "-min", "-dense", "-x"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def expected_libs(variant, lock):
    monitor = source_monitor(variant)
    if monitor is None:
        return []
    libs = [("whamm_core", CORE_LIB)]
    if monitor in USER_LIBS:
        libs.append(USER_LIBS[monitor])
    return [(name, path, lock[path]) for name, path in libs]


def expected_cells(kind, programs):
    """The plan order PROTOCOL.md states: base first, a seeded shuffle of the module variants, rotating tiers."""
    rng = random.Random(f"20261201/{kind}")
    cells = []
    for program in programs:
        mods = list(RUNS[kind]["modules"])
        rng.shuffle(mods)
        seq = ["base"] + mods[:6] + ["base-mid"] + mods[6:] + ["base-post"] if kind == "time" else ["base"] + mods
        for i, variant in enumerate(seq):
            cells += [[program, variant, TIERS[(i + j) % 4]] for j in range(4)]
    return cells


def cell_rel(run_dir, tier, program, variant, attempt):
    return f"{run_dir}/cells/{tier}/{program}/{variant}{'.retry' if attempt else ''}.json"


def arg(cmd, flag):
    return cmd[cmd.index(flag) + 1] if flag in cmd and cmd.index(flag) + 1 < len(cmd) else None


def check_inputs(tree, rep):
    seal = tree.json("results/freeze.json")
    changed = [rel for rel, digest in seal["files"].items() if not tree.exists(rel) or tree.sha(rel) != digest]
    rep.check("seal: every file in results/freeze.json has its sealed sha256", not changed,
              f"{len(seal['files'])} sealed files; changed or missing: {listed(changed)}")
    lock = tree.json("environment/inputs.lock.json")["files"]
    bad = [rel for rel, digest in lock.items() if not tree.exists(rel) or tree.sha(rel) != digest]
    rep.check("inputs: every locked input has its sha256 in environment/inputs.lock.json", not bad,
              f"{len(lock)} inputs; mismatched or missing: {listed(bad)}")
    return seal["files"], lock


def check_cohort(tree, rep):
    raw = tree.read(SORTED_TXT)
    names = [line.strip() for line in raw.decode().splitlines() if line.strip()]
    dev = [names[i - 1] for i in DEV_POSITIONS] if len(names) >= max(DEV_POSITIONS) else []
    programs = [n for n in names if n not in dev]
    ok = hashlib.sha256(raw).hexdigest() == SORTED_SHA256 and len(names) == 29 == len(set(names))
    rep.check("cohort: sorted.txt has the sealed sha256 and 29 distinct programs", ok, f"{len(names)} names")
    rep.check("cohort: positions 3, 9, 15, 21, 27 give the dev slice and the other 24 the evaluation cohort of PROTOCOL.md",
              dev == PROTOCOL_DEV and programs == PROTOCOL_EVAL, f"dev {dev}; {len(programs)} evaluation programs")
    return programs


def check_builds(tree, lock, programs, rep):
    inst, ctl = tree.json(INSTRUMENT_LOG), tree.json(CONTROLS_LOG)
    modules = {f"{SUITE}/{p}.wasm": lock[f"{SUITE}/{p}.wasm"] for p in programs}
    problems, seen = [], set()
    if inst.get("whamm") != WHAMM or inst.get("whamm_sha256") != lock[WHAMM] or inst.get("core_lib_sha256") != lock[CORE_LIB] or inst.get("cohort") != "eval":
        problems.append("instrument log header differs from the lock")
    for r in inst["records"]:
        m, p, v = r["monitor"], r["program"], r["variant"]
        if (m, p, v) in seen:
            problems.append(f"duplicate build {m} {p} {v}")
        seen.add((m, p, v))
        out = f"private/out/whamm/{m}/{p}-{v}.wasm"
        cmd = [WHAMM, "instr", "--core-lib", CORE_LIB, "--script", f"{ART}/monitors/whamm/dsl/{m}.mm", "--app", f"{SUITE}/{p}.wasm"]
        if m in USER_LIBS:
            cmd += ["--user-libs", f"{USER_LIBS[m][0]}={USER_LIBS[m][1]}"]
        cmd += (["--no-report"] if v == "noreport" else []) + ["-o", out]
        if r["output"] != out or r["cmd"] != cmd or r["returncode"] != 0:
            problems.append(f"build record {m} {p} {v} differs from the artifact call")
        modules[out] = r["sha256"]
    want = {(m, p, v) for m in MONITORS for p in programs for v in ("report", "noreport")}
    rep.check("builds: 432 Whamm modules logged once each with the artifact's own whamm instr call and exit 0",
              seen == want and not problems and len(inst["records"]) == len(want),
              f"{len(inst['records'])} records; problems: {listed(problems + [f'missing {k}' for k in sorted(want - seen)])}")

    names = {("min", False): "{m}-min", ("none", True): "{m}-x", ("min", True): "{m}-min-x",
             ("dense", False): "hotness-dense", ("dense", True): "hotness-dense-x"}
    problems, seen, probe_memory = [], set(), {}
    for r in ctl["records"]:
        m, p = r["monitor"], r["program"]
        variant = "report" if r["input"].endswith("-report.wasm") else "noreport"
        name = names.get((r["mode"], r["export_memories"]), "?").format(m=m)
        out = f"private/out/control/{name}/{p}-{variant}.wasm"
        source = f"private/out/whamm/{m}/{p}-{variant}.wasm"
        if (name, p, variant) in seen:
            problems.append(f"duplicate control {name} {p} {variant}")
        seen.add((name, p, variant))
        if r["output"] != out or r["input"] != source or r["returncode"] != 0 or r["input_sha256"] != modules.get(source):
            problems.append(f"control record {name} {p} {variant} does not match its Whamm source")
        if name == "hotness-dense-x":
            probe_memory[p] = r["probe_memory"]
        modules[out] = r["sha256"]
    want = set()
    for p in programs:
        for m in SITE:
            want |= {(f"{m}-min", p, "noreport"), (f"{m}-min", p, "report"), (f"{m}-x", p, "noreport"), (f"{m}-min-x", p, "noreport")}
        want |= {("hotness-dense", p, "noreport"), ("hotness-dense-x", p, "noreport")}
    rep.check("builds: 336 control modules logged once each, built from the logged Whamm module and exit 0",
              seen == want and not problems and len(ctl["records"]) == len(want),
              f"{len(ctl['records'])} records; problems: {listed(problems + [f'missing {k}' for k in sorted(want - seen)])}")

    failing = [c for c in ctl["checks"] if not c.get("ok")]
    amendment = [(c["program"], c["monitor"], c["sites_report"], c["sites_noreport"]) for c in failing]
    rep.check("builds: 71 of 72 control build checks pass; the one failure is symm instr-coverage, 10,173 report sites against 10,176 (AMENDMENT-1)",
              len(ctl["checks"]) == 72 and amendment == [("symm", "instr-coverage", [0, 10173], [0, 10176])]
              and ctl.get("passed") is False and not ctl.get("noreport_modules_with_unmatched_probe_accesses")
              and all(c.get("roundtrip_identical") for c in ctl["checks"]),
              f"{len(ctl['checks'])} checks; failing: {listed(amendment)}")

    on_disk = [rel for rel, digest in modules.items() if not tree.exists(rel) or tree.sha(rel) != digest]
    rep.check("builds: every module on disk has the sha256 its build log recorded", not on_disk,
              f"{len(modules)} modules (24 programs, 432 Whamm, 336 control); mismatched: {listed(on_disk)}")
    return modules, probe_memory


class Run:
    def __init__(self, kind):
        self.kind = kind
        self.spec = RUNS[kind]
        self.dir = self.spec["dir"]
        self.name = os.path.basename(self.dir)
        self.planned = []
        self.records = {}
        self.cells = {}
        self.stdout = {}
        self.cell_seconds = 0.0

    def cell(self, key, attempt=0):
        return self.cells.get((key, attempt))

    def exit_ok(self, key):
        rec, cell = self.records.get(key, {}).get(0), self.cell(key)
        return bool(rec and cell and rec["returncode"] == 0 and not rec["timed_out"]
                    and cell.get("exit_codes") == [0] and not cell.get("errors"))


def load_run(tree, kind, programs, modules, seal, lock, probe_memory, rep):
    run = Run(kind)
    spec, d = run.spec, run.dir
    plan = tree.json(f"{d}/plan.json")
    expected = expected_cells(kind, programs)
    run.planned = [tuple(c) for c in expected]
    index = {key: i for i, key in enumerate(run.planned)}
    used_modules = {module_path(p, v): modules.get(module_path(p, v)) for p, v, _ in run.planned if v not in BASES}
    tools_bad = [k for k, v in plan.get("tools_sha256", {}).items() if v != seal.get(k, lock.get(k))]
    plan_problems = []
    if plan.get("plan") != spec["plan"] or plan.get("cohort") != "eval" or plan.get("kind") != kind or plan.get("seed") != 20261201:
        plan_problems.append("plan header")
    if plan.get("programs") != programs:
        plan_problems.append("programs differ from the cohort rule")
    if plan.get("cells") != expected:
        plan_problems.append(f"cell list differs from the seeded order ({len(plan.get('cells', []))} cells against {len(expected)})")
    if plan.get("warmup") != spec["warmup"] or plan.get("runs") != spec["runs"] or plan.get("missing_modules"):
        plan_problems.append("warm-up, runs or missing modules")
    if plan.get("modules_sha256") != used_modules:
        plan_problems.append("module hashes differ from the build logs")
    if plan.get("sandbox") != SANDBOX or plan.get("env") != CELL_ENV or tools_bad or not plan.get("tools_sha256"):
        plan_problems.append(f"sandbox, environment or tool hashes ({listed(tools_bad)})")
    rep.check(f"{kind} run: plan.json holds the 24 programs, the {len(expected)} cells in the seeded order of PROTOCOL.md, the logged module hashes, the sealed tool hashes and the network-denied environment",
              not plan_problems, listed(plan_problems))

    problems = []
    last_n = -1
    for line in tree.read(f"{d}/progress.jsonl").decode().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        key = (rec.get("program"), rec.get("variant"), rec.get("tier"))
        attempt = rec.get("attempt")
        if key not in index:
            problems.append(f"unplanned record {key}")
            continue
        if attempt in run.records.setdefault(key, {}):
            problems.append(f"duplicate attempt {key} {attempt}")
        run.records[key][attempt] = rec
        out = cell_rel(d, key[2], key[0], key[1], attempt)
        if rec.get("n") != index[key] or rec["n"] < last_n or attempt not in ((0, 1) if kind == "time" else (0,)):
            problems.append(f"record order or attempt {key} {attempt}")
        last_n = max(last_n, rec.get("n", -1))
        if rec.get("out") != out or rec.get("returncode") != 0 or rec.get("timed_out"):
            problems.append(f"record path or exit {key} {attempt}")
        if not tree.exists(out) or tree.sha(out) != rec.get("out_sha256"):
            problems.append(f"cell file hash {out}")
        else:
            run.cells[(key, attempt)] = tree.json(out)
        run.cell_seconds += rec.get("seconds", 0.0)
        if kind == "time" and (key, attempt) in run.cells:
            if not close(rec.get("spread"), robust_spread(run.cells[(key, attempt)]["run_ns"]), 1e-12):
                problems.append(f"logged spread {key} {attempt}")
    missing = [k for k in run.planned if 0 not in run.records.get(k, {})]
    rep.check(f"{kind} run: progress.jsonl has one exit-0 first attempt per planned cell, in plan order, whose cell file has the logged sha256",
              not problems and not missing,
              f"{sum(len(v) for v in run.records.values())} records; missing {listed(missing)}; problems: {listed(problems)}")

    problems = []
    for (key, attempt), cell in sorted(run.cells.items()):
        p, v, t = key
        app = module_path(p, v)
        libs = [(x.get("name"), x.get("path"), x.get("sha256")) for x in cell.get("libs", [])]
        if cell.get("tier") != t or cell.get("app") != app or cell.get("app_sha256") != modules.get(app):
            problems.append(f"tier or module {key} {attempt}")
        if libs != expected_libs(v, lock):
            problems.append(f"libraries {key}")
        if cell.get("exit_codes") != [0] or cell.get("errors"):
            problems.append(f"exit {key}")
        if kind == "memory":
            mems = cell.get("memories") or {}
            if "memory" not in mems or ("-x-" in v) != (len(mems) > 1):
                problems.append(f"memories {key}")
        elif cell.get("warmup") != spec["warmup"] or cell.get("runs") != spec["runs"] or len(cell.get("run_ns", [])) != spec["runs"] \
                or len(cell.get("warmup_ns", [])) != spec["warmup"] or not all(isinstance(x, int) and x > 0 for x in cell["run_ns"]):
            problems.append(f"run counts {key} {attempt}")
        if t in ("winch", "cranelift"):
            if cell.get("wasmtime_py") != WASMTIME_PY or (kind != "memory" and cell.get("multi_memory") is not True):
                problems.append(f"wasmtime build {key}")
        else:
            argv = cell.get("exec_argv", [])
            other = V8_TIER_FLAG["turbofan" if t == "liftoff" else "liftoff"]
            if cell.get("node") != NODE_VERSION or cell.get("v8") != V8_VERSION or V8_TIER_FLAG[t] not in argv \
                    or other in argv or "--no-wasm-lazy-compilation" not in argv:
                problems.append(f"V8 flags {key}")
    rep.check(f"{kind} run: every cell file names its tier, module, sha256 and libraries as planned, exits 0 with no error and has the planned run counts and engine flags",
              not problems, listed(problems))

    extra = []
    for t in TIERS:
        for p in tree.listdir(f"{d}/cells/{t}"):
            if p not in programs:
                extra.append(f"{t}/{p}/")
                continue
            have = set(tree.listdir(f"{d}/cells/{t}/{p}"))
            want = {os.path.basename(cell_rel(d, t, p, v, a)) for (pp, v, tt), recs in run.records.items() if pp == p and tt == t for a in recs}
            extra += [f"{t}/{p}/{f}" for f in sorted(have - want)]
    rep.check(f"{kind} run: the cells folder holds no file that progress.jsonl does not account for", not extra, listed(extra))

    receipts = set(tree.listdir(f"{d}/receipts"))
    wanted = {}
    for key, recs in run.records.items():
        for attempt, rec in recs.items():
            wanted[f"{rec['n']:04d}-{attempt}-{key[2]}-{key[0]}-{key[1]}.json.gz"] = (key, attempt, rec)
    problems = [f"unexpected receipt {n}" for n in sorted(receipts - set(wanted))] + [f"missing receipt {n}" for n in sorted(set(wanted) - receipts)]
    for name in sorted(receipts & set(wanted)):
        (p, v, t), attempt, rec = wanted[name]
        r = json.loads(gzip.decompress(tree.read(f"{d}/receipts/{name}")))
        cmd = r.get("cmd", [])
        app = module_path(p, v)
        good = r.get("returncode") == 0 and not r.get("timed_out") and cmd[:3] == ["/usr/bin/sandbox-exec", "-p", SANDBOX] \
            and arg(cmd, "--tier") == t and arg(cmd, "--app") == app and arg(cmd, "--out") == rec["out"] \
            and r.get("input_sha256", {}).get(app) == modules.get(app)
        if kind != "memory":
            good = good and arg(cmd, "--warmup") == str(spec["warmup"]) and arg(cmd, "--runs") == str(spec["runs"])
        if kind in ("correct", "memory"):
            good = good and arg(cmd, "--stdout") == f"private/scratch/{run.name}/{t}/{p}/{v}.txt"
        if kind == "memory" and "-x-" in v:
            good = good and arg(cmd, "--dump") == f"private/scratch/{run.name}/{t}/{p}/{v}"
        if not good:
            problems.append(f"receipt {name}")
    rep.check(f"{kind} run: one receipt per attempt, each a sandboxed call with the planned tier, module, output and exit 0",
              not problems, f"{len(receipts)} receipts; problems: {listed(problems)}")

    if kind in ("correct", "memory"):
        problems = []
        for key in run.planned:
            rec = run.records.get(key, {}).get(0)
            cap = f"private/scratch/{run.name}/{key[2]}/{key[0]}/{key[1]}.txt"
            if rec is None:
                continue
            if not tree.exists(cap) or tree.sha(cap) != rec.get("stdout_sha256") or tree.size(cap) != rec.get("stdout_bytes"):
                problems.append(cap)
            run.stdout[key] = rec.get("stdout_sha256")
        rep.check(f"{kind} run: every captured stdout has the sha256 and size progress.jsonl recorded", not problems,
                  f"{len(run.stdout)} captures; mismatched: {listed(problems)}")

    if kind == "memory":
        problems, run.probe = [], {}
        for key in run.planned:
            p, v, t = key
            cell = run.cell(key)
            if cell is None or "-x-" not in v:
                continue
            for mem, info in cell.get("memories", {}).items():
                if mem == "memory":
                    continue
                dump = f"private/scratch/{run.name}/{t}/{p}/{v}/{mem}.bin.gz"
                if not tree.exists(dump):
                    problems.append(f"missing {dump}")
                    continue
                length, digest, data = tree.gunzip_digest(dump)
                if length != info.get("bytes") or digest != info.get("sha256"):
                    problems.append(dump)
                if v in ("hotness-x-noreport", "hotness-dense-x-noreport") and mem == f"mem{probe_memory.get(p)}":
                    run.probe[key] = data
        rep.check("memory run: every probe-memory dump decompresses to the size and sha256 its cell recorded", not problems,
                  listed(problems))

    summary = tree.json(f"{d}/summary.json")
    retries = sum(1 for recs in run.records.values() if 1 in recs)
    rep.check(f"{kind} run: summary.json counts match the progress log",
              summary.get("plan") == spec["plan"] and summary.get("cells") == len(run.planned) and summary.get("skipped_cells") == 0
              and summary.get("failed_attempts") == 0 and summary.get("retries") == retries,
              f"cells {summary.get('cells')}, retries {summary.get('retries')} against {retries} retry records")
    return run


# Correctness and memory flags, recomputed from hashes and dumps.

def correctness(C, M, programs):
    def same(run, keys):
        vals = [run.stdout.get(k) for k in keys]
        return None not in vals and len(set(vals)) == 1

    def mem0(key):
        cell = M.cell(key)
        return ((cell or {}).get("memories") or {}).get("memory", {}).get("sha256")

    def plain(p, v):
        """A module the memory run executes: exits 0, prints what the program prints, leaves program memory unchanged."""
        return {"exit_ok": all(M.exit_ok((p, v, t)) for t in TIERS),
                "output_equals_uninstrumented": all(M.stdout.get((p, v, t)) is not None and M.stdout.get((p, v, t)) == M.stdout.get((p, "base", t)) for t in TIERS),
                "program_memory_equals_uninstrumented": all(mem0((p, v, t)) is not None and mem0((p, v, t)) == mem0((p, "base", t)) for t in TIERS)}

    def report(p, v):
        keys = [(p, v, t) for t in TIERS]
        return {"report_all_tiers": all(C.cell(k) is not None for k in keys),
                "report_exit_ok": all(C.exit_ok(k) for k in keys),
                "report_identical_across_tiers": same(C, keys),
                "report_nonempty": all((C.records.get(k, {}).get(0) or {}).get("stdout_bytes", 0) > 0 for k in keys)}

    def exports(p, v):
        f = plain(p, v)
        return all(f.values())

    def memories(key):
        cell = M.cell(key)
        return {n: (i.get("bytes"), i.get("sha256")) for n, i in ((cell or {}).get("memories") or {}).items()}

    flags = {}
    for p in programs:
        base_keys = [(p, "base", t) for t in TIERS]
        rec = {"base_ok": all(C.exit_ok(k) and M.exit_ok(k) for k in base_keys),
               "base_output_identical_across_tiers": same(C, base_keys) and same(M, base_keys)
               and C.stdout.get(base_keys[0]) == M.stdout.get(base_keys[0]),
               "monitors": {}, "controls": {}}
        for m in MONITORS:
            f = {**report(p, f"{m}-report"), **plain(p, f"{m}-noreport")}
            f["ok"] = all(f.values())
            rec["monitors"][m] = f
        for m in SITE:
            f = {**report(p, f"{m}-min-report"), **plain(p, f"{m}-min-noreport")}
            f["report_equals_whamm_report"] = all(C.stdout.get((p, f"{m}-min-report", t)) is not None
                                                  and C.stdout.get((p, f"{m}-min-report", t)) == C.stdout.get((p, f"{m}-report", t)) for t in TIERS)
            f["export_variants_ok"] = exports(p, f"{m}-x-noreport") and exports(p, f"{m}-min-x-noreport")
            f["probe_memory_identical_to_whamm"] = all(memories((p, f"{m}-min-x-noreport", t)) == memories((p, f"{m}-x-noreport", t))
                                                       and len(memories((p, f"{m}-x-noreport", t))) > 1 for t in TIERS)
            f["ok"] = all(f.values())
            rec["controls"][m] = f
        f = plain(p, "hotness-dense-noreport")
        f["export_variants_ok"] = exports(p, "hotness-x-noreport") and exports(p, "hotness-dense-x-noreport")
        f["same_counters_as_whamm"] = all(dense_matches(M.probe.get((p, "hotness-x-noreport", t)), M.probe.get((p, "hotness-dense-x-noreport", t))) for t in TIERS)
        f["ok"] = all(f.values())
        rec["dense"] = f
        flags[p] = rec
    return flags


def dense_matches(whamm, dense):
    """Dense byte 28 + 4i holds Whamm's counter at byte 28 + 32i; every other byte of both memories is zero."""
    if whamm is None or dense is None:
        return False
    sites = (len(whamm) - 28) // 32
    if 28 + 4 * sites > len(dense):
        return False
    w_counters = bytearray(len(whamm))
    d_counters = bytearray(len(dense))
    for i in range(sites):
        a, b = 28 + 32 * i, 28 + 4 * i
        if whamm[a:a + 4] != dense[b:b + 4]:
            return False
        w_counters[a:a + 4] = whamm[a:a + 4]
        d_counters[b:b + 4] = dense[b:b + 4]
    return bytes(w_counters) == whamm and bytes(d_counters) == dense


# Timing analysis.

class Timing:
    def __init__(self, run, programs, flags):
        self.programs = programs
        self.flags = flags
        self.status, self.used, self.first_spread = {}, {}, {}
        self.retry_problems = []
        for key in run.planned:
            first, retry = run.cell(key, 0), run.cell(key, 1)
            if first is None or not run.exit_ok(key):
                self.status[key] = "failed"
                continue
            s0 = robust_spread(first["run_ns"])
            self.first_spread[key] = s0
            if s0 <= SPREAD_LIMIT:
                if retry is not None:
                    self.retry_problems.append(f"{key}: retried at spread {s0:.4f}")
                self.status[key], self.used[key] = "ok_first", first["run_ns"]
            elif retry is None:
                self.retry_problems.append(f"{key}: spread {s0:.4f} with no retry")
                self.status[key] = "noisy"
            elif robust_spread(retry["run_ns"]) <= SPREAD_LIMIT:
                self.status[key], self.used[key] = "ok_after_retry", retry["run_ns"]
            else:
                self.status[key] = "noisy"
        self.cache = {}

    def usable(self, p, v, t):
        return (p, v, t) in self.used

    def value(self, p, v, t, stat="median"):
        runs = self.used[(p, v, t)]
        return statistics.median(runs) if stat == "median" else mean(runs)

    def tu(self, p, t, stat="median"):
        key = ("tu", p, t, stat)
        if key not in self.cache:
            vals = [self.value(p, b, t, stat) for b in BASES if self.usable(p, b, t)]
            self.cache[key] = gmean(vals) if len(vals) >= 2 else None
        return self.cache[key]

    def tu_envelope(self, p, t):
        cells = [self.used[(p, b, t)] for b in BASES if self.usable(p, b, t)]
        return gmean([min(c) for c in cells]), gmean([max(c) for c in cells])

    def ro(self, p, v, t, stat="median"):
        return self.value(p, v, t, stat) / self.tu(p, t, stat)

    def ro_envelope(self, p, v, t):
        tu_min, tu_max = self.tu_envelope(p, t)
        runs = self.used[(p, v, t)]
        return min(runs) / tu_max, max(runs) / tu_min

    def drift(self, p, t):
        vals = [self.value(p, b, t) for b in BASES if self.usable(p, b, t)]
        return max(vals) / min(vals) if len(vals) >= 2 else None

    def monitor_ok(self, p, m):
        return self.flags[p]["monitors"][m]["ok"]

    def control_ok(self, p, m):
        return self.flags[p]["controls"][m]["ok"]


def k_cell(T, engine, variant, floor, ok, stat="median", programs=None):
    tb, to = ENGINES[engine]
    log_k, excluded, opt_free = {}, {}, 0
    for p in programs if programs is not None else T.programs:
        if not ok(p):
            excluded[p] = "correctness"
        elif T.tu(p, tb, stat) is None or T.tu(p, to, stat) is None:
            excluded[p] = "uninstrumented"
        elif not (T.usable(p, variant, tb) and T.usable(p, variant, to)):
            excluded[p] = "monitor cell"
        elif T.ro(p, variant, tb, stat) < floor:
            excluded[p] = "baseline floor"
        elif T.ro(p, variant, to, stat) <= 1:
            excluded[p] = "free on optimizing tier"
            opt_free += 1
        else:
            log_k[p] = math.log((T.ro(p, variant, to, stat) - 1) / (T.ro(p, variant, tb, stat) - 1))
    return {"log_k": log_k, "excluded": excluded, "opt_free": opt_free, "n": len(log_k),
            "K": math.exp(mean(list(log_k.values()))) if log_k else None}


def discordance(T, engine, variant, programs):
    tb, to = ENGINES[engine]
    lower = higher = 0
    for p in programs:
        base_low, base_high = T.ro_envelope(p, variant, tb)
        opt_low, opt_high = T.ro_envelope(p, variant, to)
        if base_low > 1 and opt_high - 1 < base_low - 1:
            lower += 1
        elif opt_low - 1 > base_high - 1:
            higher += 1
    return lower, higher


def decide(c, p_dir_holm, p_eq_holm):
    lower, higher = c["discordant"]
    if c["n"] < MIN_USABLE:
        return "inconclusive", "usable"
    if c["opt_free"] > MAX_OPT_FREE:
        return "inconclusive", "free"
    if p_eq_holm < ALPHA:
        return "tie", "tie"
    if p_dir_holm < ALPHA:
        down = c["K"] < 1
        own, other = (lower, higher) if down else (higher, lower)
        if own >= MIN_DISCORDANT and own > other and sign_test(lower, higher) < ALPHA:
            return ("lower" if down else "higher"), "direction"
        return "inconclusive", "floor"
    return "inconclusive", "neither"


def reading(labels):
    if all(labels[m] == "lower" for m in PRIMARY):
        return "code-quality account supported"
    if labels["hotness"] == "higher" and labels["instr-coverage"] == "higher":
        return "state-traffic account supported"
    if all(labels[m] == "tie" for m in PRIMARY):
        return "the tier scales monitor and program alike"
    return "mixed"


def ordered(log_k, programs):
    return [log_k[p] for p in programs if p in log_k]


def with_boot(c, label, resamples, programs):
    if c["n"] >= 2:
        c["boot"] = bootstrap(ordered(c["log_k"], programs), label, resamples)
    return c


def primary_family(T, resamples, stat="median", tag="primary"):
    cells = {}
    for e in ENGINES:
        for m in PRIMARY:
            c = k_cell(T, e, f"{m}-noreport", RO_FLOOR, lambda p, m=m: T.monitor_ok(p, m), stat)
            with_boot(c, f"{tag}/{stat}/{e}/{m}", resamples, T.programs)
            c["discordant"] = discordance(T, e, f"{m}-noreport", list(c["log_k"])) if stat == "median" else None
            cells[f"{e}/{m}"] = c
    return cells


def label_family(cells, p_key):
    ok = {k: c for k, c in cells.items() if c["n"] >= 2}
    hd = holm({k: c[p_key]["p_dir"] for k, c in ok.items()})
    he = holm({k: c[p_key]["p_eq"] for k, c in ok.items()})
    md = holm_multiplier({k: c[p_key]["p_dir"] for k, c in ok.items()})
    me = holm_multiplier({k: c[p_key]["p_eq"] for k, c in ok.items()})
    for k, c in cells.items():
        c["p_dir_holm"], c["p_eq_holm"] = hd.get(k, 1.0), he.get(k, 1.0)
        c["dir_mult"], c["eq_mult"] = md.get(k, 1), me.get(k, 1)
        c["label"], c["reason"] = decide(c, c["p_dir_holm"], c["p_eq_holm"])
        ci = c[p_key].get("ci") if k in ok else None
        c["beyond_margin"] = bool(ci) and (ci[1] < 1 / MARGIN or ci[0] > MARGIN)
        if c["discordant"] is not None:
            c["sign_p"] = sign_test(*c["discordant"])


def analyse(T, resamples):
    out = {}
    cells = primary_family(T, resamples)
    for c in cells.values():
        c["t"] = t_summary(ordered(c["log_k"], T.programs)) if c["n"] >= 2 else None
    label_family(cells, "boot")
    out["primary"] = cells
    out["engine_reading"] = {e: {"labels": {m: cells[f"{e}/{m}"]["label"] for m in PRIMARY}} for e in ENGINES}
    for e, r in out["engine_reading"].items():
        r["reading"] = reading(r["labels"])

    tt = {k: {"n": c["n"], "K": c["K"], "discordant": c["discordant"], "opt_free": c["opt_free"],
              "t": c["t"], "ci_t": [math.exp(x) for x in c["t"]["ci95_log"]]} for k, c in cells.items()}
    hd = holm({k: v["t"]["p_dir"] for k, v in tt.items()})
    he = holm({k: v["t"]["p_eq"] for k, v in tt.items()})
    for k, v in tt.items():
        v["p_dir_holm"], v["p_eq_holm"] = hd[k], he[k]
        v["label"], v["reason"] = decide(v, hd[k], he[k])
        v["beyond_margin"] = v["ci_t"][1] < 1 / MARGIN or v["ci_t"][0] > MARGIN
    out["t_test"] = tt

    means = primary_family(T, resamples, stat="mean", tag="sensitivity")
    out["mean_of_runs"] = means
    drift = {}
    for e, (tb, to) in ENGINES.items():
        for m in PRIMARY:
            c = cells[f"{e}/{m}"]
            keep = [p for p in c["log_k"] if all((T.drift(p, t) or 0) <= DRIFT_LIMIT for t in (tb, to))]
            d = {"log_k": {p: c["log_k"][p] for p in keep}, "n": len(keep), "removed": c["n"] - len(keep)}
            d["K"] = math.exp(mean(list(d["log_k"].values())))
            with_boot(d, f"drift/{e}/{m}", resamples, T.programs)
            drift[f"{e}/{m}"] = d
    out["drift_excluded"] = drift
    out["leave_one_out"] = {}
    for k, c in cells.items():
        vals = list(c["log_k"].values())
        loo = [math.exp((math.fsum(vals) - x) / (len(vals) - 1)) for x in vals]
        out["leave_one_out"][k] = [min(loo), max(loo)]

    m1 = {}
    for e in ENGINES:
        lk = {m: cells[f"{e}/{m}"]["log_k"] for m in PRIMARY}
        progs = [p for p in T.programs if all(p in lk[m] for m in PRIMARY)]
        g = [(lk["icount"][p] + lk["imix"][p]) / 2 for p in progs]
        s = [(lk["hotness"][p] + lk["instr-coverage"][p]) / 2 for p in progs]
        diff = [b - a for a, b in zip(g, s)]
        m1[e] = {"n": len(progs), "K_global": math.exp(mean(g)), "K_per_site": math.exp(mean(s)),
                 "ratio": math.exp(mean(diff)), "boot": bootstrap(diff, f"m1/{e}", resamples)}
    adj = holm({e: v["boot"]["p_dir"] for e, v in m1.items()})
    mult = holm_multiplier({e: v["boot"]["p_dir"] for e, v in m1.items()})
    for e in m1:
        m1[e]["p_dir_holm"], m1[e]["mult"] = adj[e], mult[e]
    out["m1"] = m1

    g = {}
    for m in SITE:
        for t in TIERS:
            xs = []
            for p in T.programs:
                w, c = f"{m}-noreport", f"{m}-min-noreport"
                if not (T.monitor_ok(p, m) and T.control_ok(p, m)) or T.tu(p, t) is None or not (T.usable(p, w, t) and T.usable(p, c, t)):
                    continue
                rw, rc = T.ro(p, w, t), T.ro(p, c, t)
                if rw >= G_FLOOR and rc >= G_FLOOR:
                    xs.append(math.log((rw - 1) / (rc - 1)))
            g[f"{m}/{t}"] = {"n": len(xs), "G": math.exp(mean(xs)) if xs else None,
                             "boot": bootstrap(xs, f"m3/{m}/{t}", resamples) if len(xs) >= 2 else None}
    tested = {k: v["boot"]["p_dir"] for k, v in g.items() if not k.startswith("basic-blocks") and v["boot"]}
    adj, mult = holm(tested), holm_multiplier(tested)
    for k in tested:
        g[k]["p_dir_holm"], g[k]["mult"] = adj[k], mult[k]
    readings = {}
    for e, (tb, to) in ENGINES.items():
        for m in ("hotness", "instr-coverage"):
            base, opt = g[f"{m}/{tb}"], g[f"{m}/{to}"]
            costs = base.get("p_dir_holm", 1.0) < ALPHA and base["G"] > 1
            approaches = opt["boot"] is not None and opt["boot"]["ci"][1] <= APPROACH_LIMIT
            readings[f"{e}/{m}"] = {"whamm_sequence_costs_time_on_baseline_tier": costs,
                                     "approaches_minimal_probe_on_optimizing_tier": approaches,
                                     "emitter_fix_is_next_step": costs and approaches}
    scaling = {}
    for e in ENGINES:
        for m in SITE:
            kw = k_cell(T, e, f"{m}-noreport", RO_FLOOR, lambda p, m=m: T.monitor_ok(p, m))
            km = k_cell(T, e, f"{m}-min-noreport", RO_FLOOR, lambda p, m=m: T.control_ok(p, m))
            both = [p for p in T.programs if p in kw["log_k"] and p in km["log_k"]]
            diff = [kw["log_k"][p] - km["log_k"][p] for p in both]
            scaling[f"{e}/{m}"] = {"K_whamm": kw["K"], "K_min": km["K"], "n_both": len(both),
                                   "ratio": math.exp(mean(diff)) if diff else None,
                                   "boot": bootstrap(diff, f"scaling/{e}/{m}", resamples) if len(diff) >= 2 else None}
    out["m3"] = {"G": g, "readings": readings, "tier_scaling": scaling}

    s1 = {}
    for e in ENGINES:
        for m in MONITORS:
            s1[f"{e}/{m}"] = with_boot(k_cell(T, e, f"{m}-noreport", RO_FLOOR, lambda p, m=m: T.monitor_ok(p, m)), f"s1/{e}/{m}", resamples, T.programs)
        s1[f"{e}/basic-blocks/floor-1.05"] = with_boot(k_cell(T, e, "basic-blocks-noreport", G_FLOOR, lambda p: T.monitor_ok(p, "basic-blocks")),
                                                      f"s1/{e}/basic-blocks/floor", resamples, T.programs)
        lk = {m: cells[f"{e}/{m}"]["log_k"] for m in PRIMARY}
        progs = [p for p in T.programs if all(p in lk[m] for m in PRIMARY)]
        pooled = {"log_k": {p: mean([lk[m][p] for m in PRIMARY]) for p in progs}, "n": len(progs)}
        pooled["K"] = math.exp(mean(list(pooled["log_k"].values())))
        s1[f"{e}/pooled-primary"] = with_boot(pooled, f"s1/{e}/pooled", resamples, T.programs)
    for t in TIERS:
        s1[f"{t}/relative-overhead"] = {}
        for name in MONITORS + CONTROLS:
            ros = [T.ro(p, f"{name}-noreport", t) for p in T.programs if T.tu(p, t) is not None and T.usable(p, f"{name}-noreport", t)]
            s1[f"{t}/relative-overhead"][name] = gmean(ros) if ros else None
    s2 = {}
    for t in TIERS:
        xs = []
        for p in T.programs:
            a, b = "hotness-min-noreport", "hotness-dense-noreport"
            if not (T.control_ok(p, "hotness") and T.flags[p]["dense"]["ok"]) or T.tu(p, t) is None or not (T.usable(p, a, t) and T.usable(p, b, t)):
                continue
            ra, rb = T.ro(p, a, t), T.ro(p, b, t)
            if ra >= G_FLOOR and rb >= G_FLOOR:
                xs.append(math.log((ra - 1) / (rb - 1)))
        s2[t] = {"n": len(xs), "L": math.exp(mean(xs)), "boot": bootstrap(xs, f"s2/{t}", resamples)}
    ranked = sorted([p for p in T.programs if T.tu(p, "winch") is not None], key=lambda p: T.tu(p, "winch"))
    thirds = [ranked[i:i + 8] for i in (0, 8, 16)]
    s6 = {k: [{"programs": len(third), "n": len([p for p in third if p in c["log_k"]]),
               "K": math.exp(mean([c["log_k"][p] for p in third if p in c["log_k"]])) if any(p in c["log_k"] for p in third) else None}
              for third in thirds] for k, c in cells.items()}
    out["secondary"] = {"s1": s1, "s2": s2, "s6": s6, "s6_thirds": thirds}

    quality = {}
    for t in TIERS:
        keys = [k for k in T.status if k[2] == t]
        drifts = [d for d in (T.drift(p, t) for p in T.programs) if d is not None]
        quality[t] = {"cells": len(keys), "failed": sum(T.status[k] == "failed" for k in keys),
                      "noisy": sum(T.status[k] == "noisy" for k in keys),
                      "ok_after_retry": sum(T.status[k] == "ok_after_retry" for k in keys),
                      "ok_first": sum(T.status[k] == "ok_first" for k in keys),
                      "drift_max": max(drifts), "drift_median": statistics.median(drifts),
                      "drift_over_1.10": sum(d > DRIFT_LIMIT for d in drifts)}
    out["quality"] = quality

    fc = {}
    usable = [p for p in T.programs if all(T.tu(p, t) is not None for t in TIERS)]
    fc["usable_programs"] = len(usable)
    fc["F1_fewer_than_15_usable_programs"] = len(usable) < MIN_USABLE
    for e, tiers in ENGINES.items():
        bad = sum(1 for p in T.programs for m in PRIMARY if any(T.status.get((p, f"{m}-noreport", t)) in ("noisy", "failed") for t in tiers))
        share = bad / (len(T.programs) * len(PRIMARY))
        fc[f"F2_{e}_noisy_or_failed_share"] = share
        fc[f"F2_{e}_over_25_percent"] = share > FAILURE_SHARE
    for m in PRIMARY:
        n_bad = sum(1 for p in T.programs if not T.monitor_ok(p, m))
        fc[f"F3_{m}_correctness_failures"] = n_bad
        fc[f"F3_{m}_over_25_percent"] = n_bad > FAILURE_SHARE * len(T.programs)
    fc["F4_control_check_failures"] = {m: sum(1 for p in T.programs if T.monitor_ok(p, m) and not T.control_ok(p, m)) for m in SITE}
    fc["F4_m3_not_reported"] = any(fc["F4_control_check_failures"][m] > FAILURE_SHARE * sum(1 for p in T.programs if T.monitor_ok(p, m)) for m in SITE)
    out["failure_conditions"] = fc
    return out


# Comparison with the producer's outputs.

_ROOT = object()


class Comparer:
    def __init__(self, rep, producer):
        self.rep = rep
        self.producer = producer
        self.touched = set()

    def get(self, path):
        node = self.producer
        for part in path:
            node = node[part]
        self.touched.add(path)
        return node

    def has(self, path):
        node = self.producer
        try:
            for part in path:
                node = node[part]
        except (KeyError, IndexError, TypeError):
            return False
        return True

    def leaves(self, node=_ROOT, path=()):
        node = self.producer if node is _ROOT else node
        if isinstance(node, dict) and node:
            for k, v in node.items():
                yield from self.leaves(v, path + (k,))
        elif isinstance(node, list) and node and isinstance(node[0], (dict, list)):
            for i, v in enumerate(node):
                yield from self.leaves(v, path + (i,))
        else:
            yield path

    def untouched(self):
        def covered(leaf):
            return any(leaf[:len(t)] == t or t[:len(leaf)] == leaf for t in self.touched)
        return ["/".join(map(str, leaf)) for leaf in self.leaves() if not covered(leaf)]


def log_gap(a, b):
    return abs(math.log(a) - math.log(b))


def compare_correct(rep, flags, C, M, producer, programs, correct_sha):
    cmp = Comparer(rep, producer)
    diffs = []
    for p in programs:
        mine = flags[p]
        theirs = cmp.get(("programs", p))
        for key in ("base_ok", "base_output_identical_across_tiers"):
            if mine[key] != theirs.get(key):
                diffs.append(f"{p} {key}")
        for group in ("monitors", "controls"):
            if set(theirs.get(group, {})) != set(mine[group]):
                diffs.append(f"{p} {group} membership")
            for m, f in mine[group].items():
                for key, value in theirs.get(group, {}).get(m, {}).items():
                    if key not in f or f[key] != value:
                        diffs.append(f"{p} {group}/{m}/{key}")
        for key, value in theirs.get("dense", {}).items():
            if key not in mine["dense"] or mine["dense"][key] != value:
                diffs.append(f"{p} dense/{key}")
    if set(producer.get("programs", {})) != set(programs):
        diffs.append("program set")
    rep.check("correctness: every flag in correct.json equals the flag recomputed from report, stdout and memory hashes and the dumps",
              not diffs, f"{len(programs)} programs; differing flags: {listed(diffs)}")
    counts = {"programs": len(programs),
              "monitor_pairs": len(programs) * len(MONITORS),
              "monitor_pairs_ok": sum(flags[p]["monitors"][m]["ok"] for p in programs for m in MONITORS),
              "control_pairs": len(programs) * len(SITE),
              "control_pairs_ok": sum(flags[p]["controls"][m]["ok"] for p in programs for m in SITE),
              "dense_ok": sum(flags[p]["dense"]["ok"] for p in programs)}
    passed = counts["monitor_pairs_ok"] == counts["monitor_pairs"] and counts["control_pairs_ok"] == counts["control_pairs"] \
        and counts["dense_ok"] == len(programs) and all(flags[p]["base_ok"] for p in programs)
    their_counts, their_passed = cmp.get(("counts",)), cmp.get(("passed",))
    rep.check("correctness: counts and the pass flag of correct.json equal the recomputation",
              their_counts == counts and their_passed == passed, f"recomputed {counts}, passed {passed}")
    secs, runs_named = cmp.get(("cell_seconds",)), (cmp.get(("correct_run",)), cmp.get(("memory_run",)), cmp.get(("cohort",)))
    rep.check("correctness: run names, cohort and cell seconds of correct.json match the two runs",
              runs_named == (C.dir, M.dir, "eval")
              and abs(secs.get(C.dir, -1) - C.cell_seconds) < 0.01 and abs(secs.get(M.dir, -1) - M.cell_seconds) < 0.01,
              f"{C.cell_seconds:.3f} s and {M.cell_seconds:.3f} s")
    left = cmp.untouched()
    rep.check("correctness: no field of correct.json was left uncompared", not left, listed(left))
    return counts


def compare_analysis(rep, A, producer, programs, T, time_run, tree):
    cmp = Comparer(rep, producer)
    exact, ci, decisions, labels, mc_notes = [], [], [], [], []
    ci_gaps, p_gaps = [], []

    def same(path, mine, rel=1e-9):
        theirs = cmp.get(path)
        if isinstance(mine, (int, float)) and not isinstance(mine, bool) and isinstance(theirs, (int, float)) and not isinstance(theirs, bool):
            ok = close(float(mine), float(theirs), rel)
        else:
            ok = mine == theirs
        if not ok:
            exact.append(f"{'/'.join(map(str, path))}: {theirs} against {mine}")
        return ok

    def interval(path, mine):
        theirs = cmp.get(path)
        gap = max(log_gap(mine[0], theirs[0]), log_gap(mine[1], theirs[1]))
        ci_gaps.append(gap)
        if gap > CI_LOG_TOL:
            ci.append(f"{'/'.join(map(str, path))}: {theirs} against {[round(x, 4) for x in mine]}")

    def spread_of(path, mine):
        theirs = cmp.get(path)
        if abs(theirs - mine) > CI_LOG_TOL:
            ci.append(f"{'/'.join(map(str, path))}: {theirs} against {mine:.4f}")

    mc_cells = set()

    def decision(path, mine_p, boot, kind, multiplier=1, cell=None):
        theirs = cmp.get(path)
        p_gaps.append(abs(theirs - mine_p))
        if (theirs < ALPHA) != (mine_p < ALPHA):
            noise, p_true = within_monte_carlo(theirs, boot, kind, multiplier)
            text = f"{'/'.join(map(str, path))}: producer {theirs:.4f}, validator {mine_p:.4f}, validator at {PRECISE_RESAMPLES:,} resamples {min(1.0, multiplier * p_true):.4f}"
            if noise:
                mc_notes.append(text)
                if cell:
                    mc_cells.add(cell)
            else:
                decisions.append(text)

    reason_words = {"direction": "direction test rejects", "floor": "discordant-pair floor", "neither": "neither test rejects",
                    "tie": "equivalence", "usable": "usable", "free": "free"}
    for key, c in A["primary"].items():
        base = ("primary", "cells", key)
        same(base + ("K",), c["K"])
        same(base + ("n",), c["n"])
        same(base + ("opt_free_exclusions",), c["opt_free"])
        theirs_lk = cmp.get(base + ("log_k",))
        if set(theirs_lk) != set(c["log_k"]) or not all(close(theirs_lk[p], c["log_k"][p]) for p in c["log_k"]):
            exact.append(f"{key} per-program log k")
        theirs_ex = cmp.get(base + ("excluded",))
        if set(theirs_ex) != set(c["excluded"]) or any(c["excluded"][p] == "uninstrumented" and "uninstrumented" not in theirs_ex[p] for p in c["excluded"]):
            exact.append(f"{key} excluded {theirs_ex} against {c['excluded']}")
        same(base + ("discordant_lower",), c["discordant"][0])
        same(base + ("discordant_higher",), c["discordant"][1])
        same(base + ("sign_test_p",), c["sign_p"], 1e-12)
        interval(base + ("ci95",), c["boot"]["ci"])
        spread_of(base + ("boot_sd_log",), c["boot"]["sd_log"])
        decision(base + ("p_dir_holm",), c["p_dir_holm"], c["boot"], "dir", c["dir_mult"], key)
        decision(base + ("p_eq_holm",), c["p_eq_holm"], c["boot"], "eq", c["eq_mult"], key)
        decision(base + ("p_dir",), c["boot"]["p_dir"], c["boot"], "dir")
        decision(base + ("p_eq",), c["boot"]["p_eq"], c["boot"], "eq")
        their_label, their_reason = cmp.get(base + ("label",)), cmp.get(base + ("reason",))
        if their_label != c["label"]:
            labels.append(f"{key}: {their_label} ({their_reason}) against {c['label']} ({c['reason']})")
        elif reason_words[c["reason"]] not in their_reason:
            text = f"{key}: same label {c['label']}, reason '{their_reason}' against '{c['reason']}'"
            (mc_notes if key in mc_cells else labels).append(text)
        same(base + ("beyond_margin",), c["beyond_margin"])
        for f in ("mean_log", "sd_log", "se_log", "df", "p_dir", "p_eq"):
            same(base + ("t", f), c["t"][f])
        for f in ("ci95_log", "ci90_log"):
            for i in (0, 1):
                same(base + ("t", f, i), c["t"][f][i])
    for e, r in A["engine_reading"].items():
        theirs = (cmp.get(("primary", "engine_reading", e, "labels")), cmp.get(("primary", "engine_reading", e, "reading")))
        if theirs != (r["labels"], r["reading"]):
            labels.append(f"engine reading {e}: {theirs[1]} against {r['reading']}")

    for key, v in A["t_test"].items():
        base = ("sensitivity", "t_test", key)
        for f in ("mean_log", "sd_log", "se_log", "df", "p_dir", "p_eq"):
            same(base + (f,), v["t"][f])
        for f in ("ci95_log", "ci90_log"):
            for i in (0, 1):
                same(base + (f, i), v["t"][f][i])
        same(base + ("p_dir_holm",), v["p_dir_holm"])
        same(base + ("p_eq_holm",), v["p_eq_holm"])
        same(base + ("beyond_margin",), v["beyond_margin"])
        their_label, their_reason = cmp.get(base + ("label",)), cmp.get(base + ("reason",))
        if their_label != v["label"] or reason_words[v["reason"]] not in their_reason:
            labels.append(f"t test {key}: {their_label} ({their_reason}) against {v['label']} ({v['reason']})")
    for key, c in A["mean_of_runs"].items():
        base = ("sensitivity", "mean_of_runs", key)
        same(base + ("K",), c["K"])
        same(base + ("n",), c["n"])
        interval(base + ("ci95",), c["boot"]["ci"])
    for key, c in A["drift_excluded"].items():
        base = ("sensitivity", "drift_excluded", key)
        same(base + ("K",), c["K"])
        same(base + ("n",), c["n"])
        same(base + ("removed",), c["removed"])
        interval(base + ("ci95",), c["boot"]["ci"])
        spread_of(base + ("boot_sd_log",), c["boot"]["sd_log"])
        decision(base + ("p_dir",), c["boot"]["p_dir"], c["boot"], "dir")
        decision(base + ("p_eq",), c["boot"]["p_eq"], c["boot"], "eq")
    for key, rng in A["leave_one_out"].items():
        same(("sensitivity", "leave_one_out", key, 0), rng[0])
        same(("sensitivity", "leave_one_out", key, 1), rng[1])

    for e, v in A["m1"].items():
        base = ("m1", e)
        same(base + ("K_global",), v["K_global"])
        same(base + ("K_per_site",), v["K_per_site"])
        same(base + ("ratio_per_site_over_global",), v["ratio"])
        same(base + ("n",), v["n"])
        interval(base + ("ci95",), v["boot"]["ci"])
        decision(base + ("p_dir",), v["boot"]["p_dir"], v["boot"], "dir")
        decision(base + ("p_dir_holm",), v["p_dir_holm"], v["boot"], "dir", v["mult"])
    predicted = {"wasmtime": "per-site below global", "v8": "global below per-site"}
    pred_ok = cmp.get(("m1", "m2_prediction")) == predicted
    signs = {e: ("per-site below global" if v["ratio"] < 1 else "global below per-site") for e, v in A["m1"].items()}
    rep.check("M1: the stored M2 predictions are the sealed ones (PROTOCOL.md, Secondary measures)", pred_ok,
              f"recomputed signs of D: {signs}")

    for key, v in A["m3"]["G"].items():
        base = ("m3", "G", key)
        same(base + ("G",), v["G"])
        same(base + ("n",), v["n"])
        interval(base + ("ci95",), v["boot"]["ci"])
        decision(base + ("p_dir",), v["boot"]["p_dir"], v["boot"], "dir")
        if "p_dir_holm" in v:
            decision(base + ("p_dir_holm",), v["p_dir_holm"], v["boot"], "dir", v["mult"])
    for key, v in A["m3"]["readings"].items():
        for f, value in v.items():
            if cmp.get(("m3", "readings", key, f)) != value:
                labels.append(f"M3 reading {key} {f}")
    for key, v in A["m3"]["tier_scaling"].items():
        base = ("m3", "tier_scaling", key)
        same(base + ("K_min",), v["K_min"])
        same(base + ("K_whamm",), v["K_whamm"])
        same(base + ("K_whamm_over_K_min",), v["ratio"])
        same(base + ("n_both",), v["n_both"])
        if v["boot"]:
            interval(base + ("ci95",), v["boot"]["ci"])

    s1 = A["secondary"]["s1"]
    for key, v in s1.items():
        base = ("secondary", "s1", key)
        if key.endswith("relative-overhead"):
            for name, value in v.items():
                same(base + (name,), value)
            continue
        same(base + ("K",), v["K"])
        same(base + ("n",), v["n"])
        if "excluded" in producer["secondary"]["s1"][key]:
            same(base + ("excluded",), len(v["excluded"]))
        if "boot" in v:
            interval(base + ("ci95",), v["boot"]["ci"])
            spread_of(base + ("boot_sd_log",), v["boot"]["sd_log"])
            decision(base + ("p_dir",), v["boot"]["p_dir"], v["boot"], "dir")
            decision(base + ("p_eq",), v["boot"]["p_eq"], v["boot"], "eq")
    for t, v in A["secondary"]["s2"].items():
        base = ("secondary", "s2", t)
        same(base + ("L",), v["L"])
        same(base + ("n",), v["n"])
        interval(base + ("ci95",), v["boot"]["ci"])
    for key, thirds in A["secondary"]["s6"].items():
        for i, v in enumerate(thirds):
            for f in ("K", "n", "programs"):
                same(("secondary", "s6", key, i, f), v[f])
    same(("secondary", "s6_thirds"), A["secondary"]["s6_thirds"])

    for t, q in A["quality"].items():
        for f, value in q.items():
            same(("quality", t, f), value)
    same(("quality", "attempts"), sum(len(recs) for recs in time_run.records.values()))
    same(("quality", "retries"), sum(1 for recs in time_run.records.values() if 1 in recs))
    fc = A["failure_conditions"]
    for f, value in fc.items():
        same(("failure_conditions", f), value)
    same(("failure_conditions", "cell_seconds"), round(time_run.cell_seconds, 2), 1e-6)
    same(("failure_conditions", "F5_over_budget"), time_run.cell_seconds > BUDGET_S)
    settings = {"alpha": ALPHA, "g_floor": G_FLOOR, "margin": MARGIN, "max_opt_free": MAX_OPT_FREE, "min_discordant": MIN_DISCORDANT,
                "min_usable": MIN_USABLE, "resamples": RESAMPLES, "ro_floor": RO_FLOOR, "runs": TIMED, "seed": 20261201,
                "spread_limit": SPREAD_LIMIT, "warmup": WARMUP}
    same(("settings",), settings)
    same(("programs",), programs)
    same(("cohort",), "eval")
    same(("time_run",), time_run.dir)
    same(("label",), "actual local execution")
    same(("seal_sha256",), tree.sha("results/freeze.json"))
    same(("correct", "path"), CORRECT)
    same(("correct", "sha256"), tree.sha(CORRECT))

    rep.check("analysis: every deterministic value (Tu, RO, k, exclusions, K, n, discordance counts, sign tests, t tests, G, L, M1, ratios, geometric-mean RO, quality, failure flags, settings, hashes) equals the recomputation",
              not exact, f"{len(exact)} differences: {listed(exact)}")
    rep.check(f"analysis: every bootstrap interval and bootstrap spread is within {CI_LOG_TOL} in log terms of the validator's own streams",
              not ci, f"{len(ci_gaps)} intervals, largest gap {max(ci_gaps):.4f}; outside: {listed(ci)}")
    rep.check("analysis: every bootstrap and Holm-adjusted test decision at alpha 0.05 equals the validator's, apart from p-values within Monte Carlo error of the validator's 400,000-resample value",
              not decisions, f"{len(p_gaps)} p-values, largest gap {max(p_gaps):.4f}; differing decisions: {listed(decisions)}; within Monte Carlo error: {listed(mc_notes)}")
    rep.notes += [f"within Monte Carlo error: {x}" for x in mc_notes]
    rep.check("analysis: the 8 primary labels and reasons, the t-test labels, both engine readings and the M3 readings equal the recomputation",
              not labels, listed(labels))
    left = [x for x in cmp.untouched() if not x.startswith("secondary/s3/")]
    rep.check("analysis: no field of analysis.json outside S3 was left uncompared", not left, listed(left))
    return cmp


def recomputed_summary(A, flags_counts):
    cells = {}
    for key, c in A["primary"].items():
        cells[key] = {"K": round(c["K"], 6), "ci95": [round(x, 6) for x in c["boot"]["ci"]], "n": c["n"],
                      "discordant_lower": c["discordant"][0], "discordant_higher": c["discordant"][1],
                      "sign_test_p": c["sign_p"], "p_dir_holm": round(c["p_dir_holm"], 6), "p_eq_holm": round(c["p_eq_holm"], 6),
                      "label": c["label"], "beyond_margin": c["beyond_margin"], "excluded": c["excluded"]}
    return {"primary_endpoint": cells,
            "engine_reading": {e: r["reading"] for e, r in A["engine_reading"].items()},
            "t_test_labels": {k: v["label"] for k, v in A["t_test"].items()},
            "m1_ratio_per_site_over_global": {e: {"ratio": round(v["ratio"], 6), "ci95": [round(x, 6) for x in v["boot"]["ci"]], "p_dir_holm": round(v["p_dir_holm"], 6)} for e, v in A["m1"].items()},
            "m3_G": {k: {"G": round(v["G"], 6), "n": v["n"], "ci95": [round(x, 6) for x in v["boot"]["ci"]] if v["boot"] else None} for k, v in A["m3"]["G"].items()},
            "m3_readings": A["m3"]["readings"],
            "s2_L": {t: {"L": round(v["L"], 6), "n": v["n"]} for t, v in A["secondary"]["s2"].items()},
            "correctness": flags_counts,
            "quality": A["quality"],
            "failure_conditions": A["failure_conditions"]}


def validate(root, overlay=None, shared=None, resamples=RESAMPLES):
    tree = Tree(root, overlay, shared)
    rep = Report()
    out = {"report": rep}
    try:
        seal, lock = check_inputs(tree, rep)
        programs = check_cohort(tree, rep)
        modules, probe_memory = check_builds(tree, lock, programs, rep)
        runs = {k: load_run(tree, k, programs, modules, seal, lock, probe_memory, rep) for k in ("correct", "memory", "time")}
        flags = correctness(runs["correct"], runs["memory"], programs)
        counts = compare_correct(rep, flags, runs["correct"], runs["memory"], tree.json(CORRECT), programs, tree.sha(CORRECT))
        T = Timing(runs["time"], programs, flags)
        rep.check("time run: a retry exists exactly for the cells whose first robust spread is above 5%", not T.retry_problems,
                  listed(T.retry_problems))
        A = analyse(T, resamples)
        compare_analysis(rep, A, tree.json(ANALYSIS), programs, T, runs["time"], tree)
        out["recomputed"] = recomputed_summary(A, counts)
        out["cell_seconds"] = {r.dir: round(r.cell_seconds, 3) for r in runs.values()}
    except Exception as exc:
        rep.check("validator completed without an exception", False, f"{type(exc).__name__}: {exc}")
    return out


def input_hashes(root, shared):
    tree = Tree(root, None, shared)
    files = ["PROTOCOL.md", "AMENDMENT-1.md", "results/freeze.json", "environment/inputs.lock.json", ANALYSIS, CORRECT,
             INSTRUMENT_LOG, CONTROLS_LOG]
    out = {rel: tree.sha(rel) for rel in files if tree.exists(rel)}
    for spec in RUNS.values():
        for name in ("plan.json", "progress.jsonl", "summary.json"):
            out[f"{spec['dir']}/{name}"] = tree.sha(f"{spec['dir']}/{name}")
    for label, top in [("cells", "{d}/cells"), ("receipts", "{d}/receipts")]:
        for spec in RUNS.values():
            base = top.format(d=spec["dir"])
            h = hashlib.sha256()
            count = 0
            for dirpath, dirnames, filenames in os.walk(tree.path(base)):
                dirnames.sort()
                for f in sorted(filenames):
                    if f == ".DS_Store":
                        continue
                    rel = os.path.relpath(os.path.join(dirpath, f), tree.root)
                    h.update(f"{tree.sha(rel)}  {rel}\n".encode())
                    count += 1
            out[f"{base}/ (tree of {count} files)"] = h.hexdigest()
    for run in ("eval-correct-1", "eval-memory-1"):
        base = f"private/scratch/{run}"
        h = hashlib.sha256()
        count = 0
        for dirpath, dirnames, filenames in os.walk(tree.path(base)):
            dirnames.sort()
            for f in sorted(filenames):
                if f == ".DS_Store":
                    continue
                rel = os.path.relpath(os.path.join(dirpath, f), tree.root)
                h.update(f"{tree.sha(rel)}  {rel}\n".encode())
                count += 1
        out[f"{base}/ (tree of {count} files, private)"] = h.hexdigest()
    return out


# Planted corruptions. Each returns an overlay; the validator must then fail.

def _dump(obj):
    return (json.dumps(obj, indent=1) + "\n").encode()


def _progress(tree, run_dir, change):
    lines = []
    for line in tree.read(f"{run_dir}/progress.jsonl").decode().splitlines():
        rec = json.loads(line)
        new = change(rec)
        if new is not None:
            lines.append(json.dumps(new))
    return ("\n".join(lines) + "\n").encode()


def _rehash(tree, run_dir, overlay, paths):
    def change(rec):
        if rec["out"] in paths:
            rec = dict(rec, out_sha256=hashlib.sha256(overlay[rec["out"]]).hexdigest())
            if "spread" in rec:
                rec["spread"] = robust_spread(json.loads(overlay[rec["out"]])["run_ns"])
        return rec
    overlay[f"{run_dir}/progress.jsonl"] = _progress(tree, run_dir, change)
    return overlay


def corruption_cases(root):
    tree = Tree(root)
    T, C, M = RUNS["time"]["dir"], RUNS["correct"]["dir"], RUNS["memory"]["dir"]
    cases = []

    def case(name):
        def wrap(fn):
            cases.append((name, fn))
            return fn
        return wrap

    @case("reorder: the Winch hotness cells of gemm and 2mm swapped, with their progress hashes swapped too")
    def _():
        a, b = cell_rel(T, "winch", "gemm", "hotness-noreport", 0), cell_rel(T, "winch", "2mm", "hotness-noreport", 0)
        ov = {a: tree.read(b), b: tree.read(a)}
        return _rehash(tree, T, ov, {a, b})

    @case("label flip in a raw cell: the tier of a Cranelift icount cell changed to winch, progress hash updated")
    def _():
        p = cell_rel(T, "cranelift", "gemm", "icount-noreport", 0)
        cell = tree.json(p)
        cell["tier"] = "winch"
        return _rehash(tree, T, {p: _dump(cell)}, {p})

    @case("score change: the median timed run of a Winch hotness cell scaled by 1.5, progress hash and spread updated")
    def _():
        p = cell_rel(T, "winch", "atax", "hotness-noreport", 0)
        cell = tree.json(p)
        runs = cell["run_ns"]
        i = runs.index(sorted(runs)[3])
        runs[i] = int(runs[i] * 1.5)
        return _rehash(tree, T, {p: _dump(cell)}, {p})

    @case("membership: symm dropped from the timing run (plan, progress, cells and receipts)")
    def _():
        plan = tree.json(f"{T}/plan.json")
        plan["programs"] = [p for p in plan["programs"] if p != "symm"]
        plan["cells"] = [c for c in plan["cells"] if c[0] != "symm"]
        plan["modules_sha256"] = {k: v for k, v in plan["modules_sha256"].items() if "/symm-" not in k}
        ov = {f"{T}/plan.json": _dump(plan)}
        for line in tree.read(f"{T}/progress.jsonl").decode().splitlines():
            rec = json.loads(line)
            if rec["program"] == "symm":
                ov[rec["out"]] = None
                ov[f"{T}/receipts/{rec['n']:04d}-{rec['attempt']}-{rec['tier']}-{rec['program']}-{rec['variant']}.json.gz"] = None
        ov[f"{T}/progress.jsonl"] = _progress(tree, T, lambda r: None if r["program"] == "symm" else r)
        return ov

    @case("membership in the producer output: symm removed from the V8 hotness cell of analysis.json and n lowered")
    def _():
        a = tree.json(ANALYSIS)
        c = a["primary"]["cells"]["v8/hotness"]
        del c["log_k"]["symm"]
        c["n"] -= 1
        return {ANALYSIS: _dump(a)}

    @case("cell duplicated: a Liftoff icount cell copied over the imix cell of the same program, progress hash updated")
    def _():
        a, b = cell_rel(T, "liftoff", "gemm", "icount-noreport", 0), cell_rel(T, "liftoff", "gemm", "imix-noreport", 0)
        return _rehash(tree, T, {b: tree.read(a)}, {b})

    @case("report hash altered: one stdout_sha256 of a TurboFan hotness report changed in the correctness progress log")
    def _():
        def change(rec):
            if (rec["program"], rec["variant"], rec["tier"]) == ("gemm", "hotness-report", "turbofan"):
                rec = dict(rec, stdout_sha256=hashlib.sha256(b"altered").hexdigest())
            return rec
        return {f"{C}/progress.jsonl": _progress(tree, C, change)}

    @case("report altered consistently: one byte of a captured report flipped and its logged hash updated")
    def _():
        cap = "private/scratch/eval-correct-1/turbofan/gemm/hotness-report.txt"
        data = bytearray(tree.read(cap))
        data[-2] = ord("9") if data[-2] != ord("9") else ord("8")
        data = bytes(data)

        def change(rec):
            if (rec["program"], rec["variant"], rec["tier"]) == ("gemm", "hotness-report", "turbofan"):
                rec = dict(rec, stdout_sha256=hashlib.sha256(data).hexdigest())
            return rec
        return {cap: data, f"{C}/progress.jsonl": _progress(tree, C, change)}

    @case("memory hash altered: the program-memory sha256 of a Liftoff imix cell changed, progress hash updated")
    def _():
        p = cell_rel(M, "liftoff", "atax", "imix-noreport", 0)
        cell = tree.json(p)
        cell["memories"]["memory"]["sha256"] = hashlib.sha256(b"altered").hexdigest()
        return _rehash(tree, M, {p: _dump(cell)}, {p})

    @case("memory dump altered: one counter of a dense probe-memory dump changed, with the cell and progress hashes updated")
    def _():
        p = cell_rel(M, "winch", "gemm", "hotness-dense-x-noreport", 0)
        cell = tree.json(p)
        name = next(n for n in cell["memories"] if n != "memory" and cell["memories"][n]["bytes"] > 65536)
        dump = f"private/scratch/eval-memory-1/winch/gemm/hotness-dense-x-noreport/{name}.bin.gz"
        data = bytearray(gzip.decompress(tree.read(dump)))
        i = next(k for k in range(28, len(data), 4) if struct.unpack_from("<I", data, k)[0] > 0)
        struct.pack_into("<I", data, i, struct.unpack_from("<I", data, i)[0] + 1)
        data = bytes(data)
        cell["memories"][name]["sha256"] = hashlib.sha256(data).hexdigest()
        ov = {dump: gzip.compress(data, mtime=0), p: _dump(cell)}
        return _rehash(tree, M, ov, {p})

    @case("label flip in the producer output: wasmtime hotness relabelled lower in analysis.json")
    def _():
        a = tree.json(ANALYSIS)
        a["primary"]["cells"]["wasmtime/hotness"]["label"] = "lower"
        return {ANALYSIS: _dump(a)}

    @case("label flip in the producer output: one correctness flag set to false in correct.json")
    def _():
        c = tree.json(CORRECT)
        c["programs"]["gemm"]["monitors"]["hotness"]["program_memory_equals_uninstrumented"] = False
        c["programs"]["gemm"]["monitors"]["hotness"]["ok"] = False
        return {CORRECT: _dump(c)}

    @case("score change in the producer output: K of the V8 imix cell raised by 1%")
    def _():
        a = tree.json(ANALYSIS)
        a["primary"]["cells"]["v8/imix"]["K"] *= 1.01
        return {ANALYSIS: _dump(a)}

    @case("retry choice: one retry file and its progress record and receipt removed")
    def _():
        rec = next(json.loads(l) for l in tree.read(f"{T}/progress.jsonl").decode().splitlines() if json.loads(l)["attempt"] == 1)
        receipt = f"{T}/receipts/{rec['n']:04d}-1-{rec['tier']}-{rec['program']}-{rec['variant']}.json.gz"
        progress = _progress(tree, T, lambda r: None if (r["out"] == rec["out"]) else r)
        summary = tree.json(f"{T}/summary.json")
        summary["retries"] -= 1
        return {rec["out"]: None, receipt: None, f"{T}/progress.jsonl": progress, f"{T}/summary.json": _dump(summary)}

    @case("interval moved: the lower 95% bound of wasmtime imix in analysis.json lowered by 0.05 in log terms")
    def _():
        a = tree.json(ANALYSIS)
        a["primary"]["cells"]["wasmtime/imix"]["ci95"][0] *= math.exp(-0.05)
        return {ANALYSIS: _dump(a)}

    return cases


def run_corruptions(root, shared, resamples):
    results = []
    for name, build in corruption_cases(root):
        overlay = build()
        out = validate(root, overlay, shared, resamples)
        failed = [c["name"] for c in out["report"].checks if not c["ok"]]
        results.append({"name": name, "rejected": not out["report"].passed, "failed_checks": failed})
        print(f"  {'rejected' if failed else 'NOT REJECTED'}: {name} ({len(failed)} failed checks)", flush=True)
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=PKG, help="package root to validate (default: this package)")
    ap.add_argument("--out", default="results/extension-validation.json", help="output, relative to the root unless absolute")
    ap.add_argument("--no-corruption", action="store_true", help="skip the planted-corruption tests")
    ap.add_argument("--resamples", type=int, default=RESAMPLES)
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    out_path = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
    if os.path.exists(out_path):
        sys.exit(f"refusing to overwrite {out_path}")
    started = time.time()
    shared = {}
    result = validate(root, None, shared, a.resamples)
    rep = result["report"]
    for c in rep.checks:
        print(f"{'ok  ' if c['ok'] else 'FAIL'} {c['name']}" + ("" if c["ok"] else f"\n      {c['detail']}"), flush=True)
    corruption = [] if a.no_corruption else run_corruptions(root, shared, a.resamples)
    record = {
        "validator": "validate/validate_extension.py",
        "label": "separately implemented local validation",
        "scope": "PROTOCOL.md, Validation scope; S3 compile-time summaries are outside it and are not compared",
        "independence": ("Written by a separate agent from PROTOCOL.md, the raw outputs and the paper's RO definition, and run on the "
                         "first outputs before that agent opened any producer script. It imports no producer module and reuses no "
                         "producer code; its bootstrap streams use their own seeds. Points the protocol leaves open (base-cell drift "
                         "over the usable base cells, discordance envelopes from the geometric means of each base cell's fastest and "
                         "slowest run, the order of exclusion reasons) were fixed before the first comparison. The agent had read the "
                         "stage 9 summary in CONTINUATION.md, so it was not blind to the claimed results. Separate context, not "
                         "independent replication."),
        "inputs": input_hashes(root, shared),
        "passed": rep.passed and all(t["rejected"] for t in corruption) and (bool(corruption) or a.no_corruption),
        "checks": rep.checks,
        "notes": rep.notes,
        "corruption_tests": corruption,
        "recomputed": result.get("recomputed", {}),
        "cell_seconds": result.get("cell_seconds", {}),
        "resamples": a.resamples,
        "seconds": round(time.time() - started, 1),
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    n_ok = sum(c["ok"] for c in rep.checks)
    print(f"{n_ok} of {len(rep.checks)} checks passed; {sum(t['rejected'] for t in corruption)} of {len(corruption)} corruptions rejected; "
          f"passed: {record['passed']}; wrote {out_path}")
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""Write public/data.json from validated results only.

Refuses to run if a validation did not pass, if a validated input changed after its validation,
or if the clean-rerun record or its kept outputs differ from the hashes recorded for them.
Per-program values come from the sealed analysis code (scripts/eval_analyze.py, read only),
and every one is compared with results/extension/analysis.json before anything is written.
build/check_projection.py then recomputes all of them without importing that code.
"""
import hashlib
import json
import math
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True
WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PKG = os.path.dirname(WEB)
OUT = os.path.join(WEB, "public", "data.json")
sys.path.insert(0, os.path.join(PKG, "scripts"))
import eval_analyze as ea  # noqa: E402
import protocol_common as pc  # noqa: E402

PACKAGE_VERSION = "1.0.0"
TIME_RUN = "results/extension/eval-time-1"
ANALYSIS = "results/extension/analysis.json"
CORRECT = "results/extension/correct.json"
RERUN = "results/rerun.json"
RERUN_ANALYSIS = "results/rerun-1/analysis.json"
DISPOSITION = "results/rerun-disposition.json"
VALIDATION = "results/extension-validation.json"
VARIANTS = pc.BASES + [f"{m}-noreport" for m in pc.PRIMARY] + ["hotness-min-noreport", "instr-coverage-min-noreport"]
PER_SITE = ["hotness", "instr-coverage"]
CLAIM_KEYS = ("id", "text", "display_values", "label", "placement", "rerun", "evidence")

# Short figures shown in the result table and the lane heads, each tied to the claim that states it.
SHOWN = {
    "v8/icount": {"K": ("C3", "0.30"), "ci": [("C4", "0.27"), ("C4", "0.33")]},
    "v8/imix": {"K": ("C3", "0.38"), "ci": [("C4", "0.32"), ("C4", "0.43")]},
    "v8/hotness": {"K": ("C3", "2.12"), "ci": [("C4", "1.94"), ("C4", "2.31")]},
    "v8/instr-coverage": {"K": ("C3", "2.24"), "ci": [("C4", "2.05"), ("C4", "2.43")]},
    "wasmtime/icount": {"K": ("C5", "0.45"), "ci": [("C5", "0.35"), ("C5", "0.56")]},
    "wasmtime/imix": {"K": ("C5", "1.53"), "ci": [("C5", "1.20"), ("C5", "1.87")]},
    "wasmtime/hotness": {"K": ("C5", "0.84"), "ci": [("C5", "0.70"), ("C5", "1.00")]},
    "wasmtime/instr-coverage": {"K": ("C6", "0.74"), "ci": [("C6", "0.59"), ("C6", "0.90")],
                                "rerun_K": ("C6", "0.76"), "rerun_ci": [("C6", "0.61"), ("C6", "0.92")]},
}
CELL_CLAIMS = {"v8": ["C3", "C4"], "wasmtime": ["C5", "C6"]}


def sha256(rel):
    return pc.sha256(os.path.join(PKG, rel))


def read(rel):
    with open(os.path.join(PKG, rel)) as f:
        return json.load(f)


TREE = re.compile(r"^(?P<base>.+)/ \(tree of (?P<count>\d+) files(?P<private>, private)?\)$")


def tree_sha256(base):
    """The validator's digest of a directory: sha256 over '<file sha256>  <package path>' lines in walk order."""
    h, count = hashlib.sha256(), 0
    for dirpath, dirnames, filenames in os.walk(os.path.join(PKG, base)):
        dirnames.sort()
        for f in sorted(filenames):
            if f == ".DS_Store":
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), PKG)
            h.update(f"{sha256(rel)}  {rel}\n".encode())
            count += 1
    return h.hexdigest(), count


def check_inputs():
    """Return the sha256 of every file the projection reads, after checking the validation chain."""
    names = [f for f in os.listdir(os.path.join(PKG, "results")) if f.endswith("-validation.json")]
    assert names, "no validation results"
    for name in names:
        rec = read(f"results/{name}")
        assert rec["passed"] is True, f"{name} did not pass"
        for rel, digest in rec["inputs"].items():
            tree = TREE.match(rel)
            if not tree:
                assert sha256(rel) == digest, f"{rel} changed after {name}"
            elif tree["private"] and not os.path.isdir(os.path.join(PKG, tree["base"])):
                continue  # private trees are not shipped and the projection never reads them
            else:
                assert tree_sha256(tree["base"]) == (digest, int(tree["count"])), f"{tree['base']} changed after {name}"
    val = read(VALIDATION)
    for rel in (ANALYSIS, CORRECT):
        assert val["inputs"].get(rel) == sha256(rel), f"{rel} is not the validated file"
    disp = read(DISPOSITION)
    assert disp["disposition"] == "non-match reported", "rerun non-match not reported"
    assert disp["rerun_record_sha256"] == sha256(RERUN), "results/rerun.json differs from its disposition record"
    rerun = read(RERUN)
    assert rerun["kept_outputs"][RERUN_ANALYSIS] == sha256(RERUN_ANALYSIS), "rerun analysis differs from the rerun record"
    assert rerun["first_outputs"][ANALYSIS] == sha256(ANALYSIS), "first-run analysis differs from the rerun record"
    files = [ANALYSIS, CORRECT, RERUN, RERUN_ANALYSIS, DISPOSITION, VALIDATION, "claims.json", f"{TIME_RUN}/plan.json", f"{TIME_RUN}/summary.json"]
    return {rel: sha256(rel) for rel in files}


def close(a, b, tol=1e-12):
    return a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def runs_table(tm):
    """Per tier and program, one entry per VARIANTS item: [reason, median, first attempt's runs, retry's runs]."""
    out = {}
    root = os.path.join(PKG, TIME_RUN, "cells")
    for tier in pc.TIERS:
        for p in tm.programs:
            row = []
            for v in VARIANTS:
                first = ea.read_json(os.path.join(root, tier, p, f"{v}.json"))
                retry_path = os.path.join(root, tier, p, f"{v}.retry.json")
                retry = ea.read_json(retry_path) if os.path.exists(retry_path) else None
                row.append([tm.reason[(tier, p, v)], tm.val[(tier, p, v)], first.get("run_ns"), retry.get("run_ns") if retry else None])
            out.setdefault(tier, {})[p] = row
    return out


def short(x):
    """Derived values keep 12 significant digits; the checks compare them with a relative tolerance of 1e-9."""
    if isinstance(x, float):
        return float(f"{x:.12g}")
    if isinstance(x, list):
        return [short(v) for v in x]
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return x


def cases_table(tm, analysis, rerun_analysis, ok_pair, ok_control):
    cases, control = {}, {}
    for eng, (b, o) in pc.ENGINES.items():
        for mon in pc.PRIMARY:
            cell = analysis["primary"]["cells"][f"{eng}/{mon}"]
            rcell = rerun_analysis["primary"]["cells"][f"{eng}/{mon}"]
            xs, excluded = ea.k_values(tm, eng, mon, lambda p, m=mon: ok_pair(p, m))
            assert xs.keys() == cell["log_k"].keys() and all(close(xs[p], cell["log_k"][p]) for p in xs), f"{eng}/{mon} log k"
            assert excluded == cell["excluded"], f"{eng}/{mon} exclusions"
            assert close(math.exp(statistics.mean(xs.values())), cell["K"]), f"{eng}/{mon} K"
            rows, lower, higher = {}, 0, 0
            for p in tm.programs:
                env = tm.envelope(eng, p, mon) if p in xs else None
                move = None
                if p in xs:
                    move = "lower" if env and env[1] < 1 else "higher" if env and env[0] > 1 else "noise"
                    lower += move == "lower"
                    higher += move == "higher"
                rows[p] = {"ro_base": tm.ro(b, p, mon), "ro_opt": tm.ro(o, p, mon), "log_k": xs.get(p),
                           "envelope": list(env) if env else None, "move": move, "excluded": excluded.get(p),
                           "rerun_log_k": rcell["log_k"].get(p), "rerun_excluded": rcell["excluded"].get(p)}
            assert (lower, higher) == (cell["discordant_lower"], cell["discordant_higher"]), f"{eng}/{mon} discordant counts"
            cases[f"{eng}/{mon}"] = rows
            if mon not in PER_SITE:
                continue
            km, excluded_min = ea.k_values(tm, eng, f"{mon}-min", lambda p, m=mon: ok_pair(p, m) and ok_control(p, m))
            scaling = analysis["m3"]["tier_scaling"][f"{eng}/{mon}"]
            assert close(math.exp(statistics.mean(km.values())), scaling["K_min"]), f"{eng}/{mon} K_min"
            crow = {}
            for p in tm.programs:
                g = {t: ea.overhead_ratio(tm, t, p, mon, f"{mon}-min") if ok_pair(p, mon) and ok_control(p, mon) else None for t in (b, o)}
                crow[p] = {"log_k_min": km.get(p), "excluded_min": excluded_min.get(p), "log_g": g}
            for t in (b, o):
                vals = [r["log_g"][t] for r in crow.values() if r["log_g"][t] is not None]
                assert close(math.exp(statistics.mean(vals)), analysis["m3"]["G"][f"{mon}/{t}"]["G"]), f"{mon}/{t} G"
            control[f"{eng}/{mon}"] = crow
    return cases, control


def cell_summaries(analysis, rerun_analysis, claims):
    out = {}
    for name, show in SHOWN.items():
        res = {}
        for run, an in (("first", analysis), ("rerun", rerun_analysis)):
            c = an["primary"]["cells"][name]
            res[run] = {"K": c["K"], "ci95": c["ci95"], "n": c["n"], "label": c["label"], "reason": c["reason"],
                        "discordant": [c["discordant_lower"], c["discordant_higher"]], "sign_test_p": c["sign_test_p"]}
        for key, pairs in show.items():
            for cid, value in pairs if isinstance(pairs, list) else [pairs]:
                assert value in claims[cid]["display_values"], f"{name}: {value} is not a display value of {cid}"
        sealed = [("K", res["first"]["K"]), ("ci", res["first"]["ci95"])]
        if "rerun_K" in show:
            sealed += [("rerun_K", res["rerun"]["K"]), ("rerun_ci", res["rerun"]["ci95"])]
        for key, number in sealed:
            pairs = show[key] if isinstance(show[key], list) else [show[key]]
            numbers = number if isinstance(number, list) else [number]
            for (cid, value), x in zip(pairs, numbers):
                assert f"{x:.2f}" == value, f"{name} {key}: sealed {x} does not round to {value}"
        res["shown"] = {k: ([list(p) for p in v] if isinstance(v, list) else list(v)) for k, v in show.items()}
        res["claims"] = CELL_CLAIMS[name.split("/")[0]]
        res["label_matched"] = res["first"]["label"] == res["rerun"]["label"]
        out[name] = res
    return out


def default_case(cases):
    rows = {p: r for p, r in cases["v8/hotness"].items() if r["log_k"] is not None}
    order = sorted(rows, key=lambda p: rows[p]["log_k"])
    assert len(order) % 2 == 1, "the median rule needs an odd count"
    return {"engine": "v8", "monitor": "hotness", "program": order[len(order) // 2],
            "rule": "the program with the median k among the usable programs of the V8 hotness cell, first run"}


def main():
    sources = check_inputs()
    analysis, rerun_analysis = read(ANALYSIS), read(RERUN_ANALYSIS)
    plan = read(f"{TIME_RUN}/plan.json")
    tm = ea.Timing(ea.load_time_run(os.path.join(PKG, TIME_RUN)), plan["programs"])
    assert tm.programs == analysis["programs"], "program order differs from the analysis"
    ok_pair, ok_control, _ = ea.correctness_flags(read(CORRECT))
    claims = {c["id"]: c for c in read("claims.json")["claims"]}
    cases, control = cases_table(tm, analysis, rerun_analysis, ok_pair, ok_control)
    data = {
        "schema": 1,
        "package_version": PACKAGE_VERSION,
        "sources": sources,
        "claims": [{**{k: c[k] for k in CLAIM_KEYS}, "affected": bool(c.get("affected_by_rerun_non_match")),
                    "methods_only": bool(c.get("methods_and_limits_only"))} for c in claims.values()],
        "engines": [{"id": eng, "name": "V8" if eng == "v8" else "wasmtime", "base": b, "opt": o} for eng, (b, o) in sorted(pc.ENGINES.items(), key=lambda e: e[0] != "v8")],
        "tier_names": {"winch": "Winch", "cranelift": "Cranelift", "liftoff": "Liftoff", "turbofan": "TurboFan"},
        "monitors": [{"id": m, "class": "global counter" if m in pc.GLOBAL_CLASS else "per-site record"} for m in pc.PRIMARY],
        "programs": tm.programs,
        "cell_path": TIME_RUN + "/cells/{tier}/{program}/{variant}.json",
        "retry_path": TIME_RUN + "/cells/{tier}/{program}/{variant}.retry.json",
        "variants": VARIANTS,
        "settings": {k: analysis["settings"][k] for k in ("runs", "warmup", "spread_limit", "ro_floor", "g_floor", "margin", "min_discordant")},
        "cells": short(cell_summaries(analysis, rerun_analysis, claims)),
        "runs": runs_table(tm),
        "tu": short({t: {p: tm.tu[(t, p)] for p in tm.programs} for t in pc.TIERS}),
        "cases": short(cases),
        "control": short(control),
    }
    data["default_case"] = default_case(cases)
    body = json.dumps(data, sort_keys=True)
    data["data_sha256"] = hashlib.sha256(body.encode()).hexdigest()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(data, f, sort_keys=True, separators=(",", ":"))
    print(f"wrote website/public/data.json ({os.path.getsize(OUT)} bytes, data sha256 {data['data_sha256']})")


if __name__ == "__main__":
    main()

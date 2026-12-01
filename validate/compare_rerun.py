#!/usr/bin/env python3
"""Compare the clean rerun with the first outputs under PROTOCOL.md, Rerun tolerance.

Exact: the sha256 of every no-report module and of every control module built from one; every
report and stdout hash; every memory hash and dump; every correctness flag and the pairs excluded
for correctness. Report modules, and the minimal-probe report modules built from them, may differ
in sha256; their report output must match instead, which the stdout rule already covers.
Within tolerance: the 8 primary labels; |log K| change at most 0.10 where both runs have 15 or more
usable programs; usable programs within 2; |log G| change at most 0.10 for every M3 value; the
geometric-mean RO of every monitor and control on every tier within a factor of 1.10.
Not compared: run times, cell seconds, timestamps, receipts, retry counts and p-values.
Imports nothing from scripts/.

    python3 validate/compare_rerun.py [--rerun private/rerun-1/projects/<slug>] [--out results/rerun.json]
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import shutil
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = os.path.basename(PKG)
EXT = "results/extension"
RUNS = {"correct": f"{EXT}/eval-correct-1", "memory": f"{EXT}/eval-memory-1", "time": f"{EXT}/eval-time-1"}
LOG_K_TOL, N_TOL, LOG_G_TOL, RO_FACTOR = 0.10, 2, 0.10, 1.10
KEEP = ["analysis.json", "correct.json", "instrument-eval.json", "controls-eval.json",
        "eval-correct-1/summary.json", "eval-memory-1/summary.json", "eval-time-1/summary.json"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(root, rel):
    with open(os.path.join(root, rel)) as f:
        return json.load(f)


def progress(root, run):
    with open(os.path.join(root, run, "progress.jsonl")) as f:
        recs = [json.loads(line) for line in f if line.strip()]
    return {(r["program"], r["variant"], r["tier"]): r for r in recs if r["attempt"] == 0}


class Result:
    def __init__(self):
        self.rules = []
        self.differences = []

    def rule(self, name, kind, compared, diffs, cause=None):
        self.rules.append({"rule": name, "kind": kind, "compared": compared, "differing": len(diffs), "matched": not diffs})
        for d in diffs:
            self.differences.append({"rule": name, **d, **({"cause": cause} if cause else {})})


def build_maps(root):
    inst = load(root, f"{EXT}/instrument-eval.json")
    ctl = load(root, f"{EXT}/controls-eval.json")
    whamm = {r["output"]: r["sha256"] for r in inst["records"] if r["returncode"] == 0}
    control = {r["output"]: (r["input"], r["sha256"], r.get("counters"), r.get("flags")) for r in ctl["records"] if r["returncode"] == 0}
    checks = {(c["program"], c["monitor"]): c for c in ctl["checks"]}
    return whamm, control, checks, ctl.get("passed")


def on_disk(root, hashes):
    return [rel for rel, digest in hashes.items() if not os.path.exists(os.path.join(root, rel)) or sha256(os.path.join(root, rel)) != digest]


def compare(first, rerun):
    res = Result()
    w1, c1, k1, pass1 = build_maps(first)
    w2, c2, k2, pass2 = build_maps(rerun)
    disk = on_disk(first, w1) + on_disk(first, {k: v[1] for k, v in c1.items()})
    disk2 = on_disk(rerun, w2) + on_disk(rerun, {k: v[1] for k, v in c2.items()})
    res.rule("modules on disk match their build logs in both runs", "exact", len(w1) + len(c1) + len(w2) + len(c2),
             [{"item": rel, "first": "differs from log"} for rel in disk] + [{"item": rel, "rerun": "differs from log"} for rel in disk2])

    noreport = sorted(p for p in set(w1) | set(w2) if p.endswith("-noreport.wasm"))
    res.rule("sha256 of every no-report Whamm module", "exact", len(noreport),
             [{"item": p, "first": w1.get(p), "rerun": w2.get(p)} for p in noreport if w1.get(p) != w2.get(p)])
    from_noreport = sorted(p for p in set(c1) | set(c2) if (c1.get(p) or c2.get(p))[0].endswith("-noreport.wasm"))
    res.rule("sha256 of every control module built from a no-report module", "exact", len(from_noreport),
             [{"item": p, "first": (c1.get(p) or [None] * 2)[1], "rerun": (c2.get(p) or [None] * 2)[1]}
              for p in from_noreport if (c1.get(p) or [None] * 2)[1] != (c2.get(p) or [None] * 2)[1]])

    report_modules = sorted(p for p in set(w1) | set(w2) if p.endswith("-report.wasm"))
    report_controls = sorted(p for p in set(c1) | set(c2) if p not in from_noreport)
    allowed = {"whamm_report_modules": len(report_modules),
               "whamm_report_modules_with_other_sha256": [p for p in report_modules if w1.get(p) != w2.get(p)],
               "control_report_modules": len(report_controls),
               "control_report_modules_with_other_sha256": [p for p in report_controls if (c1.get(p) or [0, 0])[1] != (c2.get(p) or [0, 0])[1]]}

    stdout_diffs, compared = [], 0
    for kind in ("correct", "memory"):
        p1, p2 = progress(first, RUNS[kind]), progress(rerun, RUNS[kind])
        for key in sorted(set(p1) | set(p2)):
            compared += 1
            a, b = (p1.get(key) or {}).get("stdout_sha256"), (p2.get(key) or {}).get("stdout_sha256")
            if a is None or a != b:
                stdout_diffs.append({"item": f"{kind} {'/'.join(key)}", "first": a, "rerun": b,
                                     "first_bytes": (p1.get(key) or {}).get("stdout_bytes"), "rerun_bytes": (p2.get(key) or {}).get("stdout_bytes")})
    cause = None
    symm = [d for d in stdout_diffs if d["item"].split()[1].startswith("symm/instr-coverage") and d["item"].split()[1].split("/")[1] in ("instr-coverage-report", "instr-coverage-min-report")]
    if stdout_diffs and len(symm) == len(stdout_diffs):
        s1, s2 = k1.get(("symm", "instr-coverage"), {}), k2.get(("symm", "instr-coverage"), {})
        cause = (f"AMENDMENT-1: the first run's symm instr-coverage report module had {s1.get('sites_report', [0, '?'])[1]} probe sites "
                 f"against {s1.get('sites_noreport', [0, '?'])[1]} in its no-report module; the rerun's report module has "
                 f"{s2.get('sites_report', [0, '?'])[1]} (no-report {s2.get('sites_noreport', [0, '?'])[1]}). The minimal-probe report module is built "
                 f"from the report module, so its report differs the same way.")
    res.rule("every report and stdout hash (correctness and memory runs)", "exact", compared, stdout_diffs, cause)

    mem_diffs, dump_files, dump_bytes_differ = [], 0, []
    m1, m2 = progress(first, RUNS["memory"]), progress(rerun, RUNS["memory"])
    for key in sorted(set(m1) | set(m2)):
        a = load(first, m1[key]["out"]) if key in m1 else {}
        b = load(rerun, m2[key]["out"]) if key in m2 else {}
        if a.get("memories") != b.get("memories") or not a.get("memories"):
            mem_diffs.append({"item": "/".join(key), "first": a.get("memories"), "rerun": b.get("memories")})
        for name in (a.get("memories") or {}):
            if name == "memory":
                continue
            rel = f"private/scratch/eval-memory-1/{key[2]}/{key[0]}/{key[1]}/{name}.bin.gz"
            fa, fb = os.path.join(first, rel), os.path.join(rerun, rel)
            dump_files += 1
            if not (os.path.exists(fa) and os.path.exists(fb)):
                mem_diffs.append({"item": rel, "first": os.path.exists(fa), "rerun": os.path.exists(fb)})
                continue
            with gzip.open(fa) as x, gzip.open(fb) as y:
                if x.read() != y.read():
                    mem_diffs.append({"item": rel, "first": "dump", "rerun": "different bytes"})
            if sha256(fa) != sha256(fb):
                dump_bytes_differ.append(rel)
    res.rule("every memory hash and every probe-memory dump (decompressed bytes)", "exact", f"{len(set(m1) | set(m2))} cells, {dump_files} dumps", mem_diffs)

    cf1, cf2 = load(first, f"{EXT}/correct.json"), load(rerun, f"{EXT}/correct.json")
    flag_diffs = []
    for p in sorted(set(cf1["programs"]) | set(cf2["programs"])):
        a, b = cf1["programs"].get(p), cf2["programs"].get(p)
        if a != b:
            flag_diffs.append({"item": p, "first": a, "rerun": b})
    for key in ("counts", "passed"):
        if cf1.get(key) != cf2.get(key):
            flag_diffs.append({"item": key, "first": cf1.get(key), "rerun": cf2.get(key)})
    res.rule("every correctness flag, the counts and the pass flag of correct.json", "exact", len(cf1["programs"]), flag_diffs)

    a1, a2 = load(first, f"{EXT}/analysis.json"), load(rerun, f"{EXT}/analysis.json")

    def correctness_exclusions(a):
        out = set()
        for name, c in a["primary"]["cells"].items():
            out |= {(name, p) for p, why in c["excluded"].items() if why == "correctness"}
        return sorted(out)

    def failed_pairs(cf):
        return sorted((p, m) for p, e in cf["programs"].items() for group in ("monitors", "controls") for m, f in e[group].items() if not f["ok"])

    excl = []
    if correctness_exclusions(a1) != correctness_exclusions(a2):
        excl.append({"item": "primary cells", "first": correctness_exclusions(a1), "rerun": correctness_exclusions(a2)})
    if failed_pairs(cf1) != failed_pairs(cf2):
        excl.append({"item": "pairs failing a check", "first": failed_pairs(cf1), "rerun": failed_pairs(cf2)})
    res.rule("the list of pairs excluded for correctness", "exact", "8 primary cells and 288 checked pairs", excl)

    cells1, cells2 = a1["primary"]["cells"], a2["primary"]["cells"]
    names = sorted(cells1)
    detail = lambda c: {f: c.get(f) for f in ("K", "ci95", "n", "discordant_lower", "discordant_higher", "sign_test_p", "p_dir_holm", "reason")}
    res.rule("label of each of the 8 primary cells", "tolerance", len(names),
             [{"item": n, "first": cells1[n]["label"], "rerun": cells2[n]["label"],
               "first_detail": detail(cells1[n]), "rerun_detail": detail(cells2[n])}
              for n in names if cells1[n]["label"] != cells2[n]["label"]])
    k_diffs, k_gaps = [], {}
    for n in names:
        if cells1[n]["n"] >= 15 and cells2[n]["n"] >= 15:
            gap = abs(math.log(cells2[n]["K"]) - math.log(cells1[n]["K"]))
            k_gaps[n] = round(gap, 4)
            if gap > LOG_K_TOL:
                k_diffs.append({"item": n, "first": cells1[n]["K"], "rerun": cells2[n]["K"], "log_gap": gap})
    res.rule(f"|log K_rerun - log K_first| at most {LOG_K_TOL} where both runs have 15 or more usable programs", "tolerance", len(k_gaps), k_diffs)
    res.rule(f"usable programs per primary cell within {N_TOL}", "tolerance", len(names),
             [{"item": n, "first": cells1[n]["n"], "rerun": cells2[n]["n"]} for n in names if abs(cells1[n]["n"] - cells2[n]["n"]) > N_TOL])
    g1, g2 = a1["m3"]["G"], a2["m3"]["G"]
    g_diffs, g_gaps = [], {}
    for n in sorted(g1):
        if g1[n]["G"] is None or g2.get(n, {}).get("G") is None:
            g_diffs.append({"item": n, "first": g1[n]["G"], "rerun": g2.get(n, {}).get("G")})
            continue
        gap = abs(math.log(g2[n]["G"]) - math.log(g1[n]["G"]))
        g_gaps[n] = round(gap, 4)
        if gap > LOG_G_TOL:
            g_diffs.append({"item": n, "first": g1[n]["G"], "rerun": g2[n]["G"], "log_gap": gap})
    res.rule(f"|log G_rerun - log G_first| at most {LOG_G_TOL} for every M3 value (all 12, basic-blocks included)", "tolerance", len(g1), g_diffs)
    ro_diffs, ro_factors = [], {}
    s1a, s1b = a1["secondary"]["s1"], a2["secondary"]["s1"]
    for key in sorted(k for k in s1a if k.endswith("relative-overhead")):
        for name, v in s1a[key].items():
            w = s1b[key].get(name)
            factor = max(v / w, w / v) if v and w else None
            ro_factors[f"{key.split('/')[0]}/{name}"] = round(factor, 4) if factor else None
            if factor is None or factor > RO_FACTOR:
                ro_diffs.append({"item": f"{key.split('/')[0]}/{name}", "first": v, "rerun": w, "factor": factor})
    res.rule(f"geometric-mean RO of every monitor and control on every tier within a factor of {RO_FACTOR}", "tolerance", len(ro_factors), ro_diffs)

    descriptive = {
        "report_modules_allowed_to_differ": allowed,
        "probe_memory_dump_files_with_other_gzip_bytes": len(dump_bytes_differ),
        "build_checks": {"first_passed": pass1, "rerun_passed": pass2,
                         "first_failing": [k for k, c in k1.items() if not c["ok"]], "rerun_failing": [k for k, c in k2.items() if not c["ok"]],
                         "symm_instr_coverage": {"first": {x: k1.get(("symm", "instr-coverage"), {}).get(x) for x in ("sites_report", "sites_noreport")},
                                                 "rerun": {x: k2.get(("symm", "instr-coverage"), {}).get(x) for x in ("sites_report", "sites_noreport")}}},
        "primary": {n: {"first": {"K": cells1[n]["K"], "ci95": cells1[n].get("ci95"), "n": cells1[n]["n"], "label": cells1[n]["label"],
                                  "discordant": [cells1[n]["discordant_lower"], cells1[n]["discordant_higher"]]},
                        "rerun": {"K": cells2[n]["K"], "ci95": cells2[n].get("ci95"), "n": cells2[n]["n"], "label": cells2[n]["label"],
                                  "discordant": [cells2[n]["discordant_lower"], cells2[n]["discordant_higher"]]},
                        "log_K_gap": k_gaps.get(n)} for n in names},
        "engine_reading": {"first": {e: r["reading"] for e, r in a1["primary"]["engine_reading"].items()},
                           "rerun": {e: r["reading"] for e, r in a2["primary"]["engine_reading"].items()}},
        "t_test_labels_changed": [n for n in names if a1["sensitivity"]["t_test"][n]["label"] != a2["sensitivity"]["t_test"][n]["label"]],
        "m1": {e: {"first": a1["m1"][e]["ratio_per_site_over_global"], "rerun": a2["m1"][e]["ratio_per_site_over_global"]} for e in ("wasmtime", "v8")},
        "m3_readings_changed": [k for k in a1["m3"]["readings"] if a1["m3"]["readings"][k] != a2["m3"]["readings"][k]],
        "m3_log_G_gaps": g_gaps,
        "relative_overhead_factors": ro_factors,
        "failure_conditions_changed": [k for k in a1["failure_conditions"] if k != "cell_seconds" and a1["failure_conditions"][k] != a2["failure_conditions"][k]],
        "cell_seconds_not_compared": {"first": a1["failure_conditions"]["cell_seconds"], "rerun": a2["failure_conditions"]["cell_seconds"]},
    }
    return res, descriptive


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rerun", default=f"private/rerun-1/projects/{SLUG}")
    ap.add_argument("--out", default="results/rerun.json")
    ap.add_argument("--keep", default="results/rerun-1", help="folder for copies of the rerun's summary outputs")
    ap.add_argument("--rerun-validation", default="private/rerun-1/rerun-validation.json")
    ap.add_argument("--report-check", default="results/rerun-1/report-check.json",
                    help="output of scripts/rerun_report_check.py, attached when present")
    ap.add_argument("--note", action="append", default=[], help="a sentence recorded under notes; repeatable")
    a = ap.parse_args(argv)
    rerun = os.path.join(PKG, a.rerun)
    out = os.path.join(PKG, a.out)
    if os.path.exists(out):
        sys.exit(f"refusing to overwrite {a.out}")
    res, descriptive = compare(PKG, rerun)
    run_record = load(os.path.dirname(os.path.dirname(rerun)), "run.json")
    prep = load(os.path.dirname(os.path.dirname(rerun)), "prepare.json")
    kept = {}
    if a.keep:
        keep = os.path.join(PKG, a.keep)
        os.makedirs(keep, exist_ok=True)
        for rel in KEEP:
            dst = os.path.join(keep, rel.replace("/", "-"))
            if os.path.exists(dst):
                sys.exit(f"refusing to overwrite {os.path.relpath(dst, PKG)}")
            shutil.copyfile(os.path.join(rerun, EXT, rel), dst)
            kept[os.path.relpath(dst, PKG)] = sha256(dst)
    report_check = None
    cpath = os.path.join(PKG, a.report_check)
    if os.path.exists(cpath):
        c = json.load(open(cpath))
        reproduced = {(x["program"], x["variant"]) for x in c["checks"] if x["reproduced_on_all_tiers"]}
        report_check = {"file": a.report_check, "label": c["label"], "all_reproduced": c["all_reproduced"],
                        "pairs": [{"program": x["program"], "variant": x["variant"], "reproduced_on_all_tiers": x["reproduced_on_all_tiers"],
                                   "report_lines": {t: v["report_lines"] for t, v in x["tiers"].items()}} for x in c["checks"]],
                        "rerun_modules_equal_to_amendment_1_rebuilds": c["amendment_1_rebuilds"]["rerun_report_modules_equal_to_a_rebuild"]}
        for d in res.differences:
            parts = d["item"].split()
            if len(parts) == 2 and parts[0] == "correct":
                program, variant = parts[1].split("/")[:2]
                if (program, variant) in reproduced:
                    d["check"] = (f"the first run's {variant} module for {program}, run again in the rerun environment, "
                                  f"printed the first run's report on all 4 tiers ({a.report_check}, authored diagnostic)")
    validation = None
    vpath = os.path.join(PKG, a.rerun_validation)
    if os.path.exists(vpath):
        v = json.load(open(vpath))
        validation = {"file": a.rerun_validation, "passed": v["passed"], "checks": len(v["checks"]),
                      "failed": [c["name"] for c in v["checks"] if not c["ok"]]}
    matched = all(r["matched"] for r in res.rules)
    record = {
        "label": "clean rerun",
        "environment": ("fresh copy of the 25 sealed files and results/freeze.json in private/rerun-1/projects/<slug>/; new virtual environment "
                        "from environment/uv.lock made with uv sync --frozen --no-build --no-cache (the wasmtime 51.0.0 wheel downloaded "
                        "again, no uv cache, empty HOME); the Whamm binary, the 42 artifact inputs and wasm-tools copied and checked against "
                        "environment/inputs.lock.json, not rebuilt; Node 24.18.0 and Python 3.14.6 at their locked Homebrew paths, checked "
                        "by sha256; PYTHONDONTWRITEBYTECODE=1 and no __pycache__ in the copy; wasmtime's compilation cache is off by default "
                        "and no Node compile cache was set; the same laptop as the first run"),
        "commands": [
            "python3 scripts/clean_rerun.py prepare rerun-1",
            "cd ../../toolkit && python3 -m prt heavy -- python3 <package>/scripts/clean_rerun.py run rerun-1",
            *[" ".join(s["cmd"]).replace(os.path.dirname(PKG), "<projects>") for s in run_record.get("steps", [])],
            "python3 validate/validate_extension.py --root private/rerun-1/projects/<slug> --out ../../rerun-validation.json --no-corruption",
            "python3 scripts/rerun_report_check.py rerun-1 results/rerun-1/report-check.json",
            "python3 validate/compare_rerun.py",
        ],
        "step_exit_codes": {s["step"]: s["returncode"] for s in run_record.get("steps", [])},
        "unit_tests_in_copy_returncode": run_record.get("unit_tests_returncode"),
        "seal_and_inputs_in_copy": {"before": run_record.get("seal_and_inputs_before"), "after": run_record.get("seal_and_inputs_after")},
        "venv": {k: prep["venv"][k] for k in ("uv", "returncode", "dylib_matches_lock", "wasmtime_and_python", "home_left_empty")},
        "compared": [r["rule"] for r in res.rules],
        "rules": res.rules,
        "excluded_fields": ["run times", "cell seconds", "timestamps", "receipts", "retry counts", "p-values",
                            "sha256 of report modules and of the minimal-probe report modules built from them (their report output is compared instead)"],
        "tolerances": {"log_K": LOG_K_TOL, "usable_programs": N_TOL, "log_G": LOG_G_TOL, "relative_overhead_factor": RO_FACTOR,
                       "labels": "identical", "reading": ("the strict reading of PROTOCOL.md: every M3 value means all 12 G values, basic-blocks included, "
                                                          "and the RO rule covers the 4 control modules as well as the 9 monitors")},
        "matched": matched,
        "differences": res.differences,
        "descriptive": descriptive,
        "rerun_validation": validation,
        "report_check": report_check,
        "notes": a.note,
        "kept_outputs": kept,
        "first_outputs": {f"{EXT}/{x}": sha256(os.path.join(PKG, EXT, x)) for x in ("analysis.json", "correct.json")},
    }
    with open(out, "x") as f:
        json.dump(record, f, indent=1)
        f.write("\n")
    for r in res.rules:
        print(f"{'ok  ' if r['matched'] else 'DIFF'} [{r['kind']}] {r['rule']} ({r['compared']} compared, {r['differing']} differing)")
    print(f"matched: {matched}; wrote {a.out}")
    return 0 if matched else 1


if __name__ == "__main__":
    sys.exit(main())

"""Check a case record downloaded from the inspector. Exit 0 if it holds, 1 with the differences if not.

Usage: python3 website/tools/check_case_record.py RECORD.json [--data DATA.json] [--package DIR]

From the record alone it recomputes each cell's attempt choice and median from its saved runs, the
uninstrumented time Tu of each tier, both relative overheads, k, the run-to-run noise envelope and the
movement class, using the rules of PROTOCOL.md. With --data it also checks the record against the
site's data file: the data sha256, the claim ids and every saved run. With --package it reads the
raw timing cells named in the record and the sealed analysis, and compares those too.
Standard library only; it imports nothing from the package.
"""
import hashlib
import json
import math
import os
import statistics
import sys

RUNS_RULE = 7
BASES = ["base", "base-mid", "base-post"]
ROLES = ["baseline compiler", "optimizing compiler"]


def near(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def spread(runs):
    m = statistics.median(runs)
    return 1.4826 * statistics.median([abs(x - m) for x in runs]) / m


def check(record, data=None, package=None):
    problems = []
    fail = problems.append
    if record.get("schema") != 1 or record.get("kind") != "case-record":
        return ["not a case record (schema 1, kind case-record)"]
    for key in ("package_version", "data_sha256", "claim_ids", "case", "tiers", "derived", "rules"):
        if key not in record:
            fail(f"missing field {key}")
    if problems:
        return problems
    rules, case, derived = record["rules"], record["case"], record["derived"]
    limit, floor = rules["spread_limit"], rules["ro_floor"]
    if rules["runs"] != RUNS_RULE:
        fail(f"rules.runs is {rules['runs']}, PROTOCOL.md fixes {RUNS_RULE}")
    if len(record["tiers"]) != 2 or [t["role"] for t in record["tiers"]] != ROLES:
        return problems + ["a record holds the baseline tier and then the optimizing tier"]
    used_runs = {}
    for tier in record["tiers"]:
        medians = {}
        for cell in tier["cells"]:
            first, retry = cell["first_runs_ns"], cell["retry_runs_ns"]
            choice, used = "noisy", None
            for name, runs in (("ok", first), ("retry", retry)):
                if runs and len(runs) == RUNS_RULE and spread(runs) <= limit:
                    choice, used = name, runs
                    break
            if cell["attempt"] in ("failed", "missing"):
                choice = cell["attempt"] if used is None else choice
            if choice != cell["attempt"]:
                fail(f"{tier['tier']} {cell['variant']}: the runs give attempt {choice}, the record says {cell['attempt']}")
            median = statistics.median(used) if used else None
            if not near(median, cell["median_ns"]):
                fail(f"{tier['tier']} {cell['variant']}: median {cell['median_ns']} but the runs give {median}")
            medians[cell["variant"]] = median
            used_runs[(tier["tier"], cell["variant"])] = used
        bases = [medians[b] for b in BASES if medians.get(b)]
        tu = math.exp(sum(math.log(x) for x in bases) / len(bases)) if len(bases) >= 2 else None
        t = medians.get(f"{case['monitor']}-noreport")
        ro = t / tu if t and tu else None
        for name, got, want in (("tu_ns", tier["tu_ns"], tu), ("t_ns", tier["t_ns"], t), ("ro", tier["ro"], ro)):
            if not near(got, want):
                fail(f"{tier['tier']} {name}: record {got}, recomputed {want}")
        tier["_ro"] = ro
    (b, o) = record["tiers"]
    rb, rop = b["_ro"], o["_ro"]
    log_k = None
    if rb is not None and rop is not None and rb >= floor and rop > 1:
        log_k = math.log((rop - 1) / (rb - 1))
    if (log_k is None) != (derived["log_k"] is None) or (log_k is not None and not near(log_k, derived["log_k"])):
        fail(f"log k: record {derived['log_k']}, recomputed {log_k}")
    if log_k is not None:
        if not near(derived["k"], math.exp(log_k)):
            fail("k does not equal exp(log k)")
        ext = {}
        for tier in (b, o):
            base_runs = [used_runs[(tier["tier"], v)] for v in BASES if used_runs.get((tier["tier"], v))]
            mon = used_runs[(tier["tier"], f"{case['monitor']}-noreport")]
            gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
            ext[tier["tier"]] = (gm([min(r) for r in base_runs]), gm([max(r) for r in base_runs]), min(mon), max(mon))
        bt, ot = ext[b["tier"]], ext[o["tier"]]
        env = [(ot[2] / ot[1] - 1) / (bt[3] / bt[0] - 1), (ot[3] / ot[0] - 1) / (bt[2] / bt[1] - 1)]
        if not derived["envelope"] or not all(near(x, y) for x, y in zip(env, derived["envelope"])):
            fail(f"noise envelope: record {derived['envelope']}, recomputed {env}")
        move = "lower" if env[1] < 1 else "higher" if env[0] > 1 else "noise"
        if move != derived["move"]:
            fail(f"movement: record {derived['move']}, recomputed {move}")
    elif not derived.get("excluded"):
        fail("the record has no k but gives no exclusion reason")
    if data is not None:
        body = {k: v for k, v in data.items() if k != "data_sha256"}
        if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != data["data_sha256"]:
            fail("the data file does not match its own data_sha256")
        if record["data_sha256"] != data["data_sha256"] or record["package_version"] != data["package_version"]:
            fail("the record was exported from another data file or package version")
        ids = {c["id"] for c in data["claims"]}
        if not record["claim_ids"] or not set(record["claim_ids"]) <= ids:
            fail(f"claim ids not in the data file: {sorted(set(record['claim_ids']) - ids)}")
        variants = data["variants"]
        for tier in record["tiers"]:
            row = data["runs"][tier["tier"]][case["program"]]
            for cell in tier["cells"]:
                saved = row[variants.index(cell["variant"])]
                if [cell["attempt"], cell["median_ns"], cell["first_runs_ns"], cell["retry_runs_ns"]] != saved:
                    fail(f"{tier['tier']} {cell['variant']}: runs differ from the data file")
        cell_key = f"{case['engine']}/{case['monitor']}"
        saved_row = data["cases"][cell_key][case["program"]]
        if not near(saved_row["log_k"], derived["log_k"]) or saved_row["move"] != derived["move"]:
            fail("k or movement differs from the data file")
    if package is not None:
        for tier in record["tiers"]:
            for cell in tier["cells"]:
                for key, runs_key in (("file", "first_runs_ns"), ("retry_file", "retry_runs_ns")):
                    if not cell.get(key):
                        continue
                    path = os.path.join(package, cell[key])
                    if not os.path.exists(path):
                        fail(f"source file {cell[key]} is not in the package")
                    elif json.load(open(path)).get("run_ns") != cell[runs_key]:
                        fail(f"{cell[key]}: runs differ from the record")
        analysis = json.load(open(os.path.join(package, "results/extension/analysis.json")))
        sealed = analysis["primary"]["cells"][f"{case['engine']}/{case['monitor']}"]
        want = sealed["log_k"].get(case["program"])
        if not near(want, derived["log_k"]):
            fail(f"log k {derived['log_k']} differs from the sealed analysis ({want})")
        if derived["log_k"] is None and sealed["excluded"].get(case["program"]) != derived.get("excluded"):
            fail("the exclusion reason differs from the sealed analysis")
    return problems


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    record = json.load(open(argv[1]))
    data = json.load(open(argv[argv.index("--data") + 1])) if "--data" in argv else None
    package = argv[argv.index("--package") + 1] if "--package" in argv else None
    problems = check(record, data, package)
    case = record.get("case", {})
    for p in problems:
        print("FAIL", p)
    if not problems:
        k = record["derived"]["k"]
        print(f"case record ok: {case['program']}, {case['engine']}, {case['monitor']}; k {'none' if k is None else f'{k:.3f}'} recomputed from "
              f"{sum(len(t['cells']) for t in record['tiers'])} saved cells" + (", matches the data file" if data else "") + (" and the raw cells" if package else ""))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Planted-corruption test for check_case_record.py: good records pass, every corrupted one is rejected.

Usage: python3 website/tools/test_check_case_record.py   (after npm run build; reads website/dist/data.json)
The records are built here the same way src/export.ts builds them in the browser.
"""
import copy
import json
import math
import os
import sys

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(TOOLS)
PKG = os.path.dirname(WEB)
sys.path.insert(0, TOOLS)
import check_case_record as ccr  # noqa: E402

ROLES = ["baseline compiler", "optimizing compiler"]


def record_from_data(data, engine, monitor, program):
    eng = next(e for e in data["engines"] if e["id"] == engine)
    variants = data["variants"]
    cell = f"{engine}/{monitor}"
    row = data["cases"][cell][program]
    names = ["base", "base-mid", "base-post", f"{monitor}-noreport"] + ([f"{monitor}-min-noreport"] if f"{monitor}-min-noreport" in variants else [])
    tiers = []
    for tier, role in zip((eng["base"], eng["opt"]), ROLES):
        saved = data["runs"][tier][program]
        cells = []
        for v in names:
            reason, median, first, retry = saved[variants.index(v)]
            fill = lambda path: path.replace("{tier}", tier).replace("{program}", program).replace("{variant}", v)
            cells.append({"variant": v, "file": fill(data["cell_path"]), "retry_file": fill(data["retry_path"]) if retry else None,
                          "attempt": reason, "median_ns": median, "first_runs_ns": first, "retry_runs_ns": retry})
        tu = data["tu"][tier][program]
        t = saved[variants.index(f"{monitor}-noreport")][1]
        tiers.append({"tier": tier, "role": role, "cells": cells, "tu_ns": tu, "t_ns": t, "ro": t / tu if t and tu else None})
    return {"schema": 1, "kind": "case-record", "package_version": data["package_version"], "data_sha256": data["data_sha256"],
            "claim_ids": ["C2", "C27", "C28"] + data["cells"][cell]["claims"], "exported_at": "test",
            "case": {"engine": engine, "monitor": monitor, "program": program, "run": "first"},
            "rules": {k: data["settings"][k] for k in ("runs", "spread_limit", "ro_floor", "g_floor")}, "tiers": tiers,
            "derived": {"log_k": row["log_k"], "k": None if row["log_k"] is None else math.exp(row["log_k"]), "envelope": row["envelope"],
                        "move": row["move"], "excluded": row["excluded"]}}


def monitor_cell(rec, tier_index):
    return next(c for c in rec["tiers"][tier_index]["cells"] if c["variant"] == f"{rec['case']['monitor']}-noreport")


def main():
    data = json.load(open(os.path.join(WEB, "dist", "data.json")))
    retry_case = next((t, p, v) for t, rows in data["runs"].items() for p, row in rows.items()
                      for v, e in zip(data["variants"], row) if e[0] == "retry" and v.endswith("-noreport") and not v.endswith("min-noreport"))
    tier_engine = {e["base"]: e["id"] for e in data["engines"]} | {e["opt"]: e["id"] for e in data["engines"]}
    good = [("v8", "hotness", data["default_case"]["program"]), ("v8", "hotness", "jacobi-1d"), ("wasmtime", "instr-coverage", "symm"),
            (tier_engine[retry_case[0]], retry_case[2].removesuffix("-noreport"), retry_case[1])]
    failures = 0
    for engine, monitor, program in good:
        problems = ccr.check(record_from_data(data, engine, monitor, program), data, PKG)
        print(("ok  " if not problems else "FAIL") + f" good record {engine}/{monitor}/{program} accepted", "; ".join(problems))
        failures += bool(problems)

    base = record_from_data(data, *good[0])

    def scaled_run(r):
        c = monitor_cell(r, 1)
        runs = c["retry_runs_ns"] if c["attempt"] == "retry" else c["first_runs_ns"]
        runs[runs.index(c["median_ns"])] = int(c["median_ns"] * 1.5)

    def drop_base(r):
        c = r["tiers"][0]["cells"][0]
        c["first_runs_ns"] = [x * 3 if i % 2 else x for i, x in enumerate(c["first_runs_ns"])]

    corruptions = {
        "one timed run of the monitor cell scaled by 1.5": scaled_run,
        "k raised by 1%": lambda r: r["derived"].update(k=r["derived"]["k"] * 1.01, log_k=r["derived"]["log_k"] + math.log(1.01)),
        "movement flipped": lambda r: r["derived"].update(move="lower" if r["derived"]["move"] != "lower" else "higher"),
        "tiers swapped": lambda r: r.update(tiers=r["tiers"][::-1]),
        "data sha256 changed": lambda r: r.update(data_sha256="0" * 64),
        "unknown claim id added": lambda r: r["claim_ids"].append("C99"),
        "program renamed": lambda r: r["case"].update(program="gemm"),
        "a base cell made noisy without saying so": drop_base,
        "rule changed to 5 runs": lambda r: r["rules"].update(runs=5),
        "envelope narrowed": lambda r: r["derived"].update(envelope=[r["derived"]["envelope"][0] * 1.05, r["derived"]["envelope"][1]]),
        "excluded case given a k": None,
    }
    for name, plant in corruptions.items():
        if plant is None:
            rec = record_from_data(data, *good[1])
            rec["derived"].update(log_k=0.5, k=math.exp(0.5), excluded=None, move="higher", envelope=[1.5, 1.8])
        else:
            rec = copy.deepcopy(base)
            plant(rec)
        problems = ccr.check(rec, data, PKG)
        print(("ok  " if problems else "FAIL") + f" corruption rejected: {name}", f"({problems[0]})" if problems else "")
        failures += not problems
    print("case record checker test", "FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

"""Analyse development-slice timing runs: the baseline verdict and the discriminating-power check.

Cell value: median of the first 5 timed runs (the design's rule). Tu for a program
and tier: geometric mean of the "base" and "base-post" cell values. RO = Ti / Tu
on the same tier. Per-monitor summaries are geometric means over programs.

  baseline: timing A (Winch decides, Liftoff reported) and timing B against the
            released values in results/baseline/released-dev-slice.json, with the
            criteria stated in BASELINE_FIDELITY.md before the runs.
  power:    k = (RO_opt - 1) / (RO_base - 1) per program and primary monitor, K as
            the geometric mean, a two-level bootstrap (programs, then runs inside
            each cell), the projected interval at 24 programs, run-to-run spread,
            and the Pulley-to-Winch shift against the released interpreter-to-JIT shift.

Usage: python3 scripts/dev_analyze.py baseline <exec_run> <cli_run> <released.json> <out.json>
       python3 scripts/dev_analyze.py power <power_run> <pulley_run> <released.json> <out.json>
"""
import json
import math
import os
import random
import statistics
import sys

SEED = 20261130
RESAMPLES = 10000
DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]
SHORT3 = ["gesummv", "trmm", "syr2k"]
A_MONITORS = ["cache-sim", "hotness", "icount", "imix", "loop-tracer", "branches", "basic-blocks"]
B_MONITORS = A_MONITORS + ["instr-coverage", "call-graph"]
PRIMARY = ["icount", "imix", "hotness", "basic-blocks", "instr-coverage"]
CLASSES = {"global": ["icount", "imix"], "per_site": ["hotness", "basic-blocks", "instr-coverage"]}
PAIRS = {"wasmtime": ("winch", "cranelift"), "v8": ("liftoff", "turbofan")}
RO_FLOOR = 1.05
HALF_WIDTH_LIMIT = math.log(1.10)


def geomean(xs):
    xs = [x for x in xs if x is not None]
    if not xs or any(x <= 0 for x in xs):
        return None
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    r = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    return cov / math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))


def load_cells(run_dir):
    cells = {}
    root = os.path.join(run_dir, "cells")
    for tier in os.listdir(root):
        for program in os.listdir(os.path.join(root, tier)):
            for name in os.listdir(os.path.join(root, tier, program)):
                with open(os.path.join(root, tier, program, name)) as f:
                    rec = json.load(f)
                if rec.get("errors") or rec.get("exit_codes") != [0]:
                    raise SystemExit(f"{run_dir}: {tier} {program} {name} has errors or nonzero exit")
                cells[(tier, program, name.removesuffix(".json"))] = rec["run_ns"]
    return cells


def cell_value(runs, n=5):
    return statistics.median(runs[:n])


def cv(xs):
    return statistics.stdev(xs) / statistics.mean(xs)


def ro_table(cells, tier, programs, monitors, suffix, mean=False):
    pick = statistics.mean if mean else cell_value
    out = {}
    for p in programs:
        tu = geomean([pick(cells[(tier, p, "base")]), pick(cells[(tier, p, "base-post")])])
        for m in monitors:
            out[(p, m)] = pick(cells[(tier, p, f"{m}-{suffix}")]) / tu
    return out


def per_monitor(table, programs, monitors):
    return {m: geomean([table[(p, m)] for p in programs]) for m in monitors}


def fidelity(ours, released, monitors, cheap_count):
    mons = [m for m in monitors if released.get(m)]
    rho = spearman([ours[m] for m in mons], [released[m] for m in mons])
    order = sorted(mons, key=lambda m: -ours[m])
    level = geomean([ours[m] / released[m] for m in mons])
    return {"monitors": mons, "ours": {m: ours[m] for m in mons}, "released": {m: released[m] for m in mons},
            "our_order": order, "released_order": sorted(mons, key=lambda m: -released[m]),
            "spearman": rho, "level_ours_over_released": level,
            "cheapest": order[-cheap_count:]}


def drift(cells, tier, programs):
    return {p: cell_value(cells[(tier, p, "base-post")]) / cell_value(cells[(tier, p, "base")]) for p in programs}


def spread(cells):
    single, paired = [], []
    for runs in cells.values():
        single.append(cv(runs[:5]))
        if len(runs) >= 10:
            paired.append(cv([runs[i] + runs[i + 1] for i in range(0, 10, 2)]))
    def share(xs):
        return sum(x <= 0.05 for x in xs) / len(xs) if xs else None
    return {"cells": len(single), "median_cv_first5": statistics.median(single),
            "share_cv_le_5pct_first5": share(single), "max_cv_first5": max(single),
            "share_cv_le_5pct_pairs_of_2": share(paired),
            "median_cv_pairs_of_2": statistics.median(paired) if paired else None}


def baseline(exec_run, cli_run, released_path, out_path):
    with open(released_path) as f:
        rel = json.load(f)
    rel_exec = {m: rel["per_monitor"][m]["ro_exec_jit"] for m in B_MONITORS}
    rel_proc = {m: rel["per_monitor"][m]["ro_process_jit"] for m in B_MONITORS}
    cells = load_cells(exec_run)
    out = {"label": "actual local execution, development slice", "exec_run": exec_run, "cli_run": cli_run,
           "released": released_path, "timing_A": {}, "spread_A": {}, "drift_A": {}}
    for tier in ("winch", "liftoff"):
        tier_cells = {k: v for k, v in cells.items() if k[0] == tier}
        table = ro_table(cells, tier, DEV, B_MONITORS, "noreport")
        mon = per_monitor(table, DEV, B_MONITORS)
        fid = fidelity(mon, rel_exec, A_MONITORS, 2)
        checks = {"A1_spearman_ge_0.71": fid["spearman"] >= 0.71,
                  "A2_cache_sim_most_expensive": fid["our_order"][0] == "cache-sim",
                  "A3_basic_blocks_and_branches_cheapest": set(fid["cheapest"]) == {"basic-blocks", "branches"},
                  "A4_level_within_third_to_3": 1 / 3 <= fid["level_ours_over_released"] <= 3}
        out["timing_A"][tier] = {"per_monitor_ro": mon, "per_program_ro": {f"{p}/{m}": v for (p, m), v in table.items()},
                                 "fidelity": fid, "checks": checks, "within_tolerance": all(checks.values())}
        out["spread_A"][tier] = spread(tier_cells)
        out["drift_A"][tier] = drift(cells, tier, DEV)
    cli = load_cells(cli_run)
    table = ro_table(cli, "winch-cli", DEV, B_MONITORS, "report", mean=True)
    mon = per_monitor(table, DEV, B_MONITORS)
    fid = fidelity(mon, rel_proc, B_MONITORS, 3)
    out["timing_B"] = {"per_monitor_ro": mon, "per_program_ro": {f"{p}/{m}": v for (p, m), v in table.items()},
                       "fidelity": fid,
                       "checks": {"B1_spearman_ge_0.60": fid["spearman"] >= 0.60,
                                  "B2_basic_blocks_and_branches_in_cheapest_three":
                                      {"basic-blocks", "branches"} <= set(fid["cheapest"])}}
    out["verdict_within_tolerance"] = out["timing_A"]["winch"]["within_tolerance"]
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for tier in ("winch", "liftoff"):
        a = out["timing_A"][tier]
        print(tier, {m: round(v, 2) for m, v in a["fidelity"]["ours"].items()}, "rho", round(a["fidelity"]["spearman"], 3),
              "level", round(a["fidelity"]["level_ours_over_released"], 2), a["checks"])
        print("   instr-coverage", round(a["per_monitor_ro"]["instr-coverage"], 2), "call-graph",
              round(a["per_monitor_ro"]["call-graph"], 2), "spread", out["spread_A"][tier], "drift", out["drift_A"][tier])
    b = out["timing_B"]
    print("B", {m: round(v, 2) for m, v in b["fidelity"]["ours"].items()}, "rho", round(b["fidelity"]["spearman"], 3), b["checks"])
    print("verdict within tolerance:", out["verdict_within_tolerance"])


def k_values(cells, base_tier, opt_tier, programs, pick):
    """k per program and monitor; pairs with RO_base < 1.05 are dropped, RO_opt <= 1 makes k undefined."""
    ks, dropped, undefined = {}, [], []
    for p in programs:
        tu_b = geomean([pick(cells[(base_tier, p, "base")]), pick(cells[(base_tier, p, "base-post")])])
        tu_o = geomean([pick(cells[(opt_tier, p, "base")]), pick(cells[(opt_tier, p, "base-post")])])
        for m in PRIMARY:
            ro_b = pick(cells[(base_tier, p, f"{m}-noreport")]) / tu_b
            ro_o = pick(cells[(opt_tier, p, f"{m}-noreport")]) / tu_o
            if ro_b < RO_FLOOR:
                dropped.append(f"{p}/{m}")
            elif ro_o <= 1:
                undefined.append(f"{p}/{m}")
            else:
                ks[(p, m)] = (ro_o - 1) / (ro_b - 1)
    return ks, dropped, undefined


def summarise_k(ks, monitors):
    return geomean([v for (p, m), v in ks.items() if m in monitors])


def bootstrap(cells, base_tier, opt_tier, rng):
    logs = {"all": [], "global": [], "per_site": []}
    for _ in range(RESAMPLES):
        progs = [rng.choice(DEV) for _ in DEV]
        cache = {}

        def pick_resampled(runs, key):
            if key not in cache:
                cache[key] = statistics.median([rng.choice(runs[:5]) for _ in range(5)])
            return cache[key]
        vals = {"all": [], "global": [], "per_site": []}
        for idx, p in enumerate(progs):
            def pick(tier, variant):
                return pick_resampled(cells[(tier, p, variant)], (idx, tier, variant))
            tu_b = geomean([pick(base_tier, "base"), pick(base_tier, "base-post")])
            tu_o = geomean([pick(opt_tier, "base"), pick(opt_tier, "base-post")])
            for m in PRIMARY:
                ro_b = pick(base_tier, f"{m}-noreport") / tu_b
                ro_o = pick(opt_tier, f"{m}-noreport") / tu_o
                if ro_b < RO_FLOOR or ro_o <= 1:
                    continue
                lk = math.log((ro_o - 1) / (ro_b - 1))
                vals["all"].append(lk)
                vals["global" if m in CLASSES["global"] else "per_site"].append(lk)
        for key, xs in vals.items():
            if xs:
                logs[key].append(sum(xs) / len(xs))
    out = {}
    for key, xs in logs.items():
        xs.sort()
        lo, hi = xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]
        sd = statistics.stdev(xs)
        projected_half = 1.96 * sd * math.sqrt(len(DEV) / 24)
        out[key] = {"ci95": [math.exp(lo), math.exp(hi)], "sd_log": sd, "half_width_log_dev": (hi - lo) / 2,
                    "projected_half_width_log_24": projected_half}
    return out


def power(power_run, pulley_run, released_path, out_path):
    with open(released_path) as f:
        rel = json.load(f)
    cells = load_cells(power_run)
    rng = random.Random(SEED)
    out = {"label": "actual local execution, development slice; not evidence for the hypothesis",
           "power_run": power_run, "pulley_run": pulley_run, "engines": {}, "spread": {}, "drift": {}}
    for engine, (bt, ot) in PAIRS.items():
        ks, dropped, undefined = k_values(cells, bt, ot, DEV, cell_value)
        boot = bootstrap(cells, bt, ot, rng)
        ro = {t: per_monitor(ro_table(cells, t, DEV, PRIMARY, "noreport"), DEV, PRIMARY) for t in (bt, ot)}
        out["engines"][engine] = {
            "tiers": [bt, ot], "k": {f"{p}/{m}": v for (p, m), v in ks.items()}, "dropped_ro_below_1.05": dropped,
            "undefined_ro_opt_le_1": undefined,
            "K_all": summarise_k(ks, PRIMARY), "K_global": summarise_k(ks, CLASSES["global"]),
            "K_per_site": summarise_k(ks, CLASSES["per_site"]), "bootstrap": boot,
            "per_monitor_ro": ro,
            "P2_projected_half_width_ok": boot["all"]["projected_half_width_log_24"] <= HALF_WIDTH_LIMIT}
        for t in (bt, ot):
            out["spread"][t] = spread({k: v for k, v in cells.items() if k[0] == t})
            out["drift"][t] = drift(cells, t, DEV)
    pul = load_cells(pulley_run)
    shift = {}
    for m in PRIMARY:
        ro_w = per_monitor(ro_table(pul, "winch", SHORT3, [m], "noreport"), SHORT3, [m])[m]
        ro_p = per_monitor(ro_table(pul, "pulley", SHORT3, [m], "noreport"), SHORT3, [m])[m]
        shift[m] = {"ro_winch": ro_w, "ro_pulley": ro_p, "winch_over_pulley": ro_w / ro_p}
    rel_shift = {}
    for m in ["icount", "imix", "hotness", "basic-blocks"]:
        jit = geomean([rel["per_program"][m][p]["ro_exec_jit"] for p in SHORT3])
        intp = geomean([rel["per_program"][m][p]["ro_exec_int"] for p in SHORT3])
        rel_shift[m] = jit / intp
    ours4 = {m: shift[m]["winch_over_pulley"] for m in rel_shift}
    out["P3_interpreter_shift"] = {
        "ours_winch_over_pulley": shift, "released_jit_over_int_exec_short3": rel_shift,
        "class_order_reproduced": min(ours4["icount"], ours4["imix"]) > max(ours4["hotness"], ours4["basic-blocks"]),
        "released_class_order": min(rel_shift["icount"], rel_shift["imix"]) > max(rel_shift["hotness"], rel_shift["basic-blocks"]),
        "spearman_4": spearman([ours4[m] for m in rel_shift], [rel_shift[m] for m in rel_shift])}
    out["spread"]["pulley"] = spread({k: v for k, v in pul.items() if k[0] == "pulley"})
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for engine, e in out["engines"].items():
        print(engine, "K", e["K_all"], "global", e["K_global"], "per-site", e["K_per_site"])
        print("   boot", {k: (round(v["ci95"][0], 3), round(v["ci95"][1], 3), round(v["projected_half_width_log_24"], 4)) for k, v in e["bootstrap"].items()},
              "P2", e["P2_projected_half_width_ok"], "dropped", e["dropped_ro_below_1.05"])
    print("spread", {t: (round(s["share_cv_le_5pct_first5"], 2), round(s["median_cv_first5"], 4)) for t, s in out["spread"].items()})
    print("P3", {m: round(v["winch_over_pulley"], 2) for m, v in shift.items()}, "released", {m: round(v, 2) for m, v in rel_shift.items()},
          out["P3_interpreter_shift"]["class_order_reproduced"])


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[1] not in ("baseline", "power"):
        sys.exit(__doc__)
    (baseline if sys.argv[1] == "baseline" else power)(*sys.argv[2:])

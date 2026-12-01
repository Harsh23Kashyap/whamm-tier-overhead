"""Analysis fixed by PROTOCOL.md.

  correct    per program and variant: reports identical on every tier, control reports equal
             to Whamm's, program output and final program memory equal to the uninstrumented
             run, the min control's probe memory equal to Whamm's byte for byte, and the dense
             control holding the same counters in 4-byte slots
  endpoints  primary endpoints, mechanism checks, secondary measures, sensitivity analyses,
             quality counts and failure conditions; for the dev cohort also the projections
             to 24 programs used before the seal

The eval cohort needs an intact seal. Outputs are written in exclusive mode.

Usage: python3 scripts/eval_analyze.py correct <dev|eval> <correct_run> <memory_run> <out.json>
       python3 scripts/eval_analyze.py endpoints <dev|eval> <time_run> <correct.json> <out.json>
"""
import gzip
import json
import math
import os
import random
import statistics
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocol_common as pc  # noqa: E402

LOG_MARGIN = math.log(pc.MARGIN)
BUDGET_SECONDS = 4 * 3600


def geomean(xs):
    xs = [x for x in xs if x is not None]
    if not xs or any(x <= 0 for x in xs):
        return None
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def betacf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1 + aa * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + aa / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return h


def betainc(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * betacf(a, b, x) / a
    return 1 - front * betacf(b, a, 1 - x) / b


def t_cdf(t, df):
    tail = 0.5 * betainc(df / 2, 0.5, df / (df + t * t))
    return 1 - tail if t >= 0 else tail


def t_ppf(q, df):
    lo, hi = -1e3, 1e3
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if t_cdf(mid, df) < q else (lo, mid)
    return (lo + hi) / 2


def sign_test(n_minus, n_plus):
    n = n_minus + n_plus
    if n == 0:
        return 1.0
    k = min(n_minus, n_plus)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def holm(ps):
    """Holm-adjusted p-values (None stays None and does not count toward the family size)."""
    idx = [i for i, p in enumerate(ps) if p is not None]
    order = sorted(idx, key=lambda i: ps[i])
    adj, running = [None] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(order) - rank) * ps[i]))
        adj[i] = running
    return adj


def bootstrap(xs, name, resamples=pc.RESAMPLES):
    """Percentile bootstrap of the mean of program-level values; programs are the resampled unit."""
    n = len(xs)
    if n < 2:
        return None
    rng = random.Random(f"{pc.SEED}/{name}")
    stats = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(resamples))
    le0, ge0 = sum(s <= 0 for s in stats), sum(s >= 0 for s in stats)
    p_lo = (sum(s <= -LOG_MARGIN for s in stats) + 1) / (resamples + 1)
    p_hi = (sum(s >= LOG_MARGIN for s in stats) + 1) / (resamples + 1)
    return {"ci95_log": [stats[int(0.025 * resamples)], stats[int(0.975 * resamples) - 1]],
            "p_dir": min(1.0, 2 * (min(le0, ge0) + 1) / (resamples + 1)),
            "p_eq": max(p_lo, p_hi), "sd_log": statistics.stdev(stats)}


def t_summary(xs):
    n = len(xs)
    if n < 2:
        return None
    m, sd = statistics.mean(xs), statistics.stdev(xs)
    se = sd / math.sqrt(n)
    q = t_ppf(0.975, n - 1)
    p = 2 * (1 - t_cdf(abs(m / se), n - 1)) if se > 0 else 0.0
    q90 = t_ppf(0.95, n - 1)
    p_eq = max(1 - t_cdf((m + LOG_MARGIN) / se, n - 1), t_cdf((m - LOG_MARGIN) / se, n - 1)) if se > 0 else 0.0
    return {"mean_log": m, "sd_log": sd, "se_log": se, "ci95_log": [m - q * se, m + q * se],
            "ci90_log": [m - q90 * se, m + q90 * se], "p_dir": p, "p_eq": p_eq, "df": n - 1}


def read_json(path):
    with open(path) as f:
        return json.load(f)


def read_progress(run_dir):
    with open(os.path.join(run_dir, "progress.jsonl")) as f:
        return [json.loads(line) for line in f if line.strip()]


def valid_tool_output(rec):
    return rec is not None and rec.get("exit_codes") == [0] and not rec.get("errors")


def choose_runs(first, retry):
    """The timed runs a cell contributes, and why not when it contributes none."""
    if first is None:
        return None, "missing"
    for rec in (first, retry):
        if rec is None:
            continue
        runs = rec.get("run_ns") or []
        if valid_tool_output(rec) and len(runs) == pc.RUNS and pc.robust_spread(runs) <= pc.SPREAD_LIMIT:
            return runs, "retry" if rec is retry else "ok"
    if not valid_tool_output(first) and (retry is None or not valid_tool_output(retry)):
        return None, "failed"
    return None, "noisy"


def load_time_run(run_dir):
    cells = {}
    root = os.path.join(run_dir, "cells")
    for tier in sorted(os.listdir(root)):
        for program in sorted(os.listdir(os.path.join(root, tier))):
            for name in sorted(os.listdir(os.path.join(root, tier, program))):
                variant = name.removesuffix(".json").removesuffix(".retry")
                slot = cells.setdefault((tier, program, variant), {"first": None, "retry": None})
                slot["retry" if name.endswith(".retry.json") else "first"] = read_json(os.path.join(root, tier, program, name))
    return cells


class Timing:
    """Cell values, uninstrumented times and relative overheads of one timing run."""

    def __init__(self, cells, programs, stat=statistics.median):
        self.programs = programs
        self.runs, self.reason, self.val, self.compile_ns = {}, {}, {}, {}
        for key, slot in cells.items():
            runs, why = choose_runs(slot["first"], slot["retry"])
            self.runs[key], self.reason[key] = runs, why
            self.val[key] = stat(runs) if runs else None
            rec = slot["retry"] if why == "retry" else slot["first"]
            self.compile_ns[key] = rec.get("app_compile_ns") if rec else None
        self.tu, self.drift = {}, {}
        for tier in pc.TIERS:
            for p in programs:
                vals = [self.val.get((tier, p, b)) for b in pc.BASES]
                vals = [v for v in vals if v]
                self.tu[(tier, p)] = geomean(vals) if len(vals) >= 2 else None
                self.drift[(tier, p)] = max(vals) / min(vals) if len(vals) >= 2 else None

    def value(self, tier, p, key):
        return self.val.get((tier, p, f"{key}-noreport"))

    def ro(self, tier, p, key):
        v, tu = self.value(tier, p, key), self.tu.get((tier, p))
        return v / tu if v and tu else None

    def why_missing(self, tier, p, key):
        if not self.tu.get((tier, p)):
            return "uninstrumented cells"
        return self.reason.get((tier, p, f"{key}-noreport"), "missing")

    def envelope(self, eng, p, key):
        """Range of log k over every choice of each cell's value within its timed runs."""
        b, o = pc.ENGINES[eng]
        ext = {}
        for t in (b, o):
            base_runs = [self.runs.get((t, p, x)) for x in pc.BASES]
            base_runs = [r for r in base_runs if r]
            mon = self.runs.get((t, p, f"{key}-noreport"))
            if len(base_runs) < 2 or not mon:
                return None
            ext[t] = {"tu_min": geomean([min(r) for r in base_runs]), "tu_max": geomean([max(r) for r in base_runs]),
                      "mon_min": min(mon), "mon_max": max(mon)}
        rb_hi = ext[b]["mon_max"] / ext[b]["tu_min"] - 1
        rb_lo = ext[b]["mon_min"] / ext[b]["tu_max"] - 1
        ro_hi = ext[o]["mon_max"] / ext[o]["tu_min"] - 1
        ro_lo = ext[o]["mon_min"] / ext[o]["tu_max"] - 1
        k_low = ro_lo / rb_hi if rb_hi > 0 else -math.inf
        k_high = ro_hi / rb_lo if rb_lo > 0 else math.inf
        return k_low, k_high


def k_values(tm, eng, key, ok, floor=pc.RO_FLOOR):
    """Program-level log k for one engine and one module key, with the reason for every exclusion."""
    b, o = pc.ENGINES[eng]
    xs, excluded = {}, {}
    for p in tm.programs:
        if not ok(p):
            excluded[p] = "correctness"
            continue
        why = next((tm.why_missing(t, p, key) for t in (b, o) if tm.ro(t, p, key) is None), None)
        if why:
            excluded[p] = why
            continue
        rb, ro = tm.ro(b, p, key), tm.ro(o, p, key)
        if rb < floor:
            excluded[p] = f"RO on {b} below {floor}"
        elif ro <= 1:
            excluded[p] = f"RO on {o} at or below 1"
        else:
            xs[p] = math.log((ro - 1) / (rb - 1))
    return xs, excluded


def summarise(xs, name):
    vals = list(xs.values())
    out = {"n": len(vals), "K": math.exp(statistics.mean(vals)) if vals else None}
    boot = bootstrap(vals, name)
    if boot:
        out.update(ci95=[math.exp(v) for v in boot["ci95_log"]], p_dir=boot["p_dir"], p_eq=boot["p_eq"],
                   boot_sd_log=boot["sd_log"])
    return out


def primary_cells(tm, ok_pair, stat_name="median"):
    cells = {}
    for eng in pc.ENGINES:
        for mon in pc.PRIMARY:
            xs, excluded = k_values(tm, eng, mon, lambda p, m=mon: ok_pair(p, m))
            res = summarise(xs, f"primary/{stat_name}/{eng}/{mon}")
            res["log_k"] = xs
            res["excluded"] = excluded
            res["opt_free_exclusions"] = sum(1 for why in excluded.values() if "at or below 1" in why)
            minus = plus = 0
            for p in xs:
                env = tm.envelope(eng, p, mon)
                if env and env[1] < 1:
                    minus += 1
                elif env and env[0] > 1:
                    plus += 1
            res["discordant_lower"], res["discordant_higher"] = minus, plus
            res["sign_test_p"] = sign_test(minus, plus)
            res["t"] = t_summary(list(xs.values()))
            cells[f"{eng}/{mon}"] = res
    return cells


def label_cells(cells, method="bootstrap"):
    names = list(cells)
    get = (lambda c, k: c.get(k)) if method == "bootstrap" else (lambda c, k: (c.get("t") or {}).get(k))
    p_dir = holm([get(cells[n], "p_dir") for n in names])
    p_eq = holm([get(cells[n], "p_eq") for n in names])
    labels = {}
    for n, pd, pe in zip(names, p_dir, p_eq):
        c = cells[n]
        if c["n"] < pc.MIN_USABLE:
            lab, why = "inconclusive", f"fewer than {pc.MIN_USABLE} usable programs"
        elif c["opt_free_exclusions"] > pc.MAX_OPT_FREE:
            lab, why = "inconclusive", "too many programs with no measurable overhead on the optimizing tier"
        elif pe is not None and pe < pc.ALPHA:
            lab, why = "tie", "equivalence test rejects |log K| >= log 1.25"
        elif pd is not None and pd < pc.ALPHA:
            side = "lower" if c["K"] < 1 else "higher"
            same = c["discordant_lower"] if side == "lower" else c["discordant_higher"]
            other = c["discordant_higher"] if side == "lower" else c["discordant_lower"]
            if same >= pc.MIN_DISCORDANT and same > other and c["sign_test_p"] < pc.ALPHA:
                lab, why = side, "direction test rejects K = 1"
            else:
                lab, why = "inconclusive", "discordant-pair floor not met"
        else:
            lab, why = "inconclusive", "neither test rejects"
        ci = c.get("ci95") if method == "bootstrap" else (
            [math.exp(v) for v in c["t"]["ci95_log"]] if c.get("t") else None)
        beyond = bool(ci) and (ci[1] < 1 / pc.MARGIN or ci[0] > pc.MARGIN)
        labels[n] = {"label": lab, "reason": why, "p_dir_holm": pd, "p_eq_holm": pe, "beyond_margin": beyond}
    return labels


def engine_reading(labels):
    out = {}
    for eng in pc.ENGINES:
        lab = {m: labels[f"{eng}/{m}"]["label"] for m in pc.PRIMARY}
        if all(v == "lower" for v in lab.values()):
            reading = "code-quality account supported"
        elif all(lab[m] == "higher" for m in pc.PER_SITE_CLASS):
            reading = "state-traffic account supported"
        elif all(v == "tie" for v in lab.values()):
            reading = "tier scales monitor and program alike"
        else:
            reading = "mixed"
        out[eng] = {"labels": lab, "reading": reading}
    return out


def program_means(per_monitor, monitors, programs):
    out = {}
    for p in programs:
        vals = [per_monitor[m][p] for m in monitors if p in per_monitor[m]]
        if len(vals) == len(monitors):
            out[p] = statistics.mean(vals)
    return out


def m1_contrast(tm, ok_pair):
    out, ps = {}, []
    for eng in pc.ENGINES:
        per = {m: k_values(tm, eng, m, lambda p, m=m: ok_pair(p, m))[0] for m in pc.PRIMARY}
        glob, site = program_means(per, pc.GLOBAL_CLASS, tm.programs), program_means(per, pc.PER_SITE_CLASS, tm.programs)
        d = {p: site[p] - glob[p] for p in tm.programs if p in glob and p in site}
        res = {"n": len(d), "K_global": math.exp(statistics.mean(glob.values())) if glob else None,
               "K_per_site": math.exp(statistics.mean(site.values())) if site else None,
               "ratio_per_site_over_global": math.exp(statistics.mean(d.values())) if d else None}
        boot = bootstrap(list(d.values()), f"m1/{eng}")
        if boot:
            res.update(ci95=[math.exp(v) for v in boot["ci95_log"]], p_dir=boot["p_dir"])
        out[eng] = res
        ps.append(res.get("p_dir"))
    for eng, p_adj in zip(pc.ENGINES, holm(ps)):
        out[eng]["p_dir_holm"] = p_adj
    out["m2_prediction"] = {"wasmtime": "per-site below global", "v8": "global below per-site"}
    return out


def overhead_ratio(tm, tier, p, num_key, den_key):
    tu, a, b = tm.tu.get((tier, p)), tm.value(tier, p, num_key), tm.value(tier, p, den_key)
    if not (tu and a and b) or a / tu < pc.G_FLOOR or b / tu < pc.G_FLOOR:
        return None
    return math.log((a - tu) / (b - tu))


def m3_control(tm, ok_pair, ok_control):
    out, names, ps = {}, [], []
    for mon in pc.PER_SITE:
        for tier in pc.TIERS:
            xs = {p: v for p in tm.programs if ok_pair(p, mon) and ok_control(p, mon)
                  and (v := overhead_ratio(tm, tier, p, mon, f"{mon}-min")) is not None}
            res = {"n": len(xs), "G": math.exp(statistics.mean(xs.values())) if xs else None}
            boot = bootstrap(list(xs.values()), f"m3/{mon}/{tier}")
            if boot:
                res.update(ci95=[math.exp(v) for v in boot["ci95_log"]], p_dir=boot["p_dir"])
            out[f"{mon}/{tier}"] = res
            if mon in pc.PER_SITE_CLASS:
                names.append(f"{mon}/{tier}")
                ps.append(res.get("p_dir"))
    for name, p_adj in zip(names, holm(ps)):
        out[name]["p_dir_holm"] = p_adj
    readings = {}
    for mon in pc.PER_SITE_CLASS:
        for eng, (b, o) in pc.ENGINES.items():
            gb, go = out[f"{mon}/{b}"], out[f"{mon}/{o}"]
            r1 = gb.get("p_dir_holm") is not None and gb["p_dir_holm"] < pc.ALPHA and gb["G"] > 1
            r2 = bool(go.get("ci95")) and go["ci95"][1] <= 1.10
            readings[f"{eng}/{mon}"] = {"whamm_sequence_costs_time_on_baseline_tier": r1,
                                         "approaches_minimal_probe_on_optimizing_tier": r2,
                                         "emitter_fix_is_next_step": r1 and r2}
    scaling = {}
    for eng in pc.ENGINES:
        for mon in pc.PER_SITE:
            kw, _ = k_values(tm, eng, mon, lambda p, m=mon: ok_pair(p, m))
            km, _ = k_values(tm, eng, f"{mon}-min", lambda p, m=mon: ok_pair(p, m) and ok_control(p, m))
            delta = {p: kw[p] - km[p] for p in kw if p in km}
            res = {"K_whamm": math.exp(statistics.mean(kw.values())) if kw else None,
                   "K_min": math.exp(statistics.mean(km.values())) if km else None, "n_both": len(delta),
                   "K_whamm_over_K_min": math.exp(statistics.mean(delta.values())) if delta else None}
            boot = bootstrap(list(delta.values()), f"m3-scaling/{eng}/{mon}")
            if boot:
                res["ci95"] = [math.exp(v) for v in boot["ci95_log"]]
            scaling[f"{eng}/{mon}"] = res
    return {"G": out, "readings": readings, "tier_scaling": scaling}


def secondary(tm, ok_pair, ok_control, ok_dense):
    s1 = {}
    for eng in pc.ENGINES:
        for mon in pc.MONITORS:
            xs, excl = k_values(tm, eng, mon, lambda p, m=mon: ok_pair(p, m))
            s1[f"{eng}/{mon}"] = {**summarise(xs, f"s1/{eng}/{mon}"), "excluded": len(excl)}
        xs, _ = k_values(tm, eng, "basic-blocks", lambda p: ok_pair(p, "basic-blocks"), floor=pc.G_FLOOR)
        s1[f"{eng}/basic-blocks/floor-1.05"] = summarise(xs, f"s1/{eng}/basic-blocks/1.05")
        per = {m: k_values(tm, eng, m, lambda p, m=m: ok_pair(p, m))[0] for m in pc.PRIMARY}
        pooled = program_means(per, pc.PRIMARY, tm.programs)
        s1[f"{eng}/pooled-primary"] = summarise(pooled, f"s1/{eng}/pooled")
        for tier in pc.ENGINES[eng]:
            ro = {m: geomean([tm.ro(tier, p, m) for p in tm.programs if ok_pair(p, m)]) for m in pc.MONITORS}
            ro.update({c: geomean([tm.ro(tier, p, c) for p in tm.programs if ok_control(p, pc.base_monitor(c))
                                   and (c != "hotness-dense" or ok_dense(p))]) for c in pc.CONTROLS})
            s1[f"{tier}/relative-overhead"] = ro
    s2 = {}
    for tier in pc.TIERS:
        xs = {p: v for p in tm.programs if ok_control(p, "hotness") and ok_dense(p)
              and (v := overhead_ratio(tm, tier, p, "hotness-min", "hotness-dense")) is not None}
        res = {"n": len(xs), "L": math.exp(statistics.mean(xs.values())) if xs else None}
        boot = bootstrap(list(xs.values()), f"s2/{tier}")
        if boot:
            res["ci95"] = [math.exp(v) for v in boot["ci95_log"]]
        s2[tier] = res
    s3 = {}
    for eng, (b, o) in pc.ENGINES.items():
        for key in ["base"] + pc.MONITORS + pc.CONTROLS:
            variant = "base" if key == "base" else f"{key}-noreport"
            comp = {t: [tm.compile_ns.get((t, p, variant)) for p in tm.programs] for t in (b, o)}
            ratio, breakeven, never = [], [], 0
            for p in tm.programs:
                cb, co = tm.compile_ns.get((b, p, variant)), tm.compile_ns.get((o, p, variant))
                vb, vo = tm.val.get((b, p, variant)), tm.val.get((o, p, variant))
                if not (cb and co and vb and vo):
                    continue
                ratio.append(co / cb)
                if vo >= vb:
                    never += 1
                elif co > cb:
                    breakeven.append((co - cb) / (vb - vo))
                else:
                    breakeven.append(0.0)
            s3[f"{eng}/{key}"] = {
                f"compile_ms_median_{t}": statistics.median([c / 1e6 for c in comp[t] if c]) if any(comp[t]) else None
                for t in (b, o)}
            s3[f"{eng}/{key}"].update(compile_ratio_median=statistics.median(ratio) if ratio else None,
                                      breakeven_executions_median=statistics.median(breakeven) if breakeven else None,
                                      programs_where_optimizing_tier_never_pays=never)
    s6 = {}
    ranked = sorted((p for p in tm.programs if tm.tu.get(("winch", p))), key=lambda p: tm.tu[("winch", p)])
    thirds = [ranked[i * len(ranked) // 3:(i + 1) * len(ranked) // 3] for i in range(3)]
    for eng in pc.ENGINES:
        for mon in pc.PRIMARY:
            xs, _ = k_values(tm, eng, mon, lambda p, m=mon: ok_pair(p, m))
            s6[f"{eng}/{mon}"] = [{"programs": len(group), "n": len([p for p in group if p in xs]),
                                   "K": math.exp(statistics.mean([xs[p] for p in group if p in xs]))
                                   if any(p in xs for p in group) else None} for group in thirds]
    return {"s1": s1, "s2": s2, "s3": s3, "s6": s6, "s6_thirds": thirds}


def leave_one_out(xs):
    if len(xs) < 3:
        return None
    vals = list(xs.values())
    ks = [math.exp((sum(vals) - v) / (len(vals) - 1)) for v in vals]
    return [min(ks), max(ks)]


def sensitivity(tm, cells_time_run, programs, ok_pair, main_cells):
    mean_cells = primary_cells(Timing(cells_time_run, programs, stat=statistics.mean), ok_pair, stat_name="mean")
    out = {"t_test": {}, "mean_of_runs": {}, "drift_excluded": {}, "leave_one_out": {}}
    t_labels = label_cells(main_cells, method="t")
    for name, c in main_cells.items():
        eng = name.split("/")[0]
        b, o = pc.ENGINES[eng]
        out["t_test"][name] = {**(c["t"] or {}), **t_labels[name]}
        out["mean_of_runs"][name] = {k: mean_cells[name].get(k) for k in ("n", "K", "ci95")}
        stable = {p: v for p, v in c["log_k"].items()
                  if all((tm.drift.get((t, p)) or 1) <= 1.10 for t in (b, o))}
        out["drift_excluded"][name] = {**summarise(stable, f"drift/{name}"), "removed": len(c["log_k"]) - len(stable)}
        out["leave_one_out"][name] = leave_one_out(c["log_k"])
    return out


def projections(cells):
    out = {}
    q975, q80 = t_ppf(0.975, 23), t_ppf(0.80, 23)
    q_dir = t_ppf(1 - pc.ALPHA / (2 * len(cells)), 23)
    for name, c in cells.items():
        vals = list(c["log_k"].values())
        if len(vals) < 3:
            out[name] = None
            continue
        sd = statistics.stdev(vals)
        se = sd / math.sqrt(24)

        def needed(q_hi, q_power):
            def fits(n):
                return (t_ppf(q_hi, n - 1) + t_ppf(q_power, n - 1)) * sd / math.sqrt(n) <= LOG_MARGIN
            lo, hi = 5, 5000
            if not fits(hi):
                return None
            while lo < hi:
                mid = (lo + hi) // 2
                lo, hi = (lo, mid) if fits(mid) else (mid + 1, hi)
            return lo
        out[name] = {"dev_programs": len(vals), "dev_K": c["K"], "sd_log_programs": sd, "se_log_24": se,
                     "half_width_log_24": q975 * se, "mde_log_24": (q_dir + q80) * se,
                     "programs_for_direction_at_margin": needed(1 - pc.ALPHA / (2 * len(cells)), 0.80),
                     "programs_for_tie_at_true_K_1": needed(1 - pc.ALPHA / len(cells), 0.90),
                     "P2r_half_width_within_margin": q975 * se <= LOG_MARGIN}
    return out


def correctness_flags(correct):
    progs = correct["programs"]

    def ok_pair(p, m):
        e = progs.get(p)
        return bool(e and e["base_ok"] and e["monitors"].get(m, {}).get("ok"))

    def ok_control(p, m):
        e = progs.get(p)
        return bool(e and e["controls"].get(m, {}).get("ok"))

    def ok_dense(p):
        e = progs.get(p)
        return bool(e and e["dense"].get("ok"))
    return ok_pair, ok_control, ok_dense


def failure_conditions(tm, correct, progress_seconds):
    progs = correct["programs"]
    usable = [p for p in tm.programs if progs.get(p, {}).get("base_ok") and all(tm.tu.get((t, p)) for t in pc.TIERS)]
    out = {"usable_programs": len(usable), "F1_fewer_than_15_usable_programs": len(usable) < pc.MIN_USABLE}
    for eng, (b, o) in pc.ENGINES.items():
        noisy = total = 0
        for mon in pc.PRIMARY:
            for p in tm.programs:
                total += 1
                noisy += any(tm.reason.get((t, p, f"{mon}-noreport")) in ("noisy", "failed") for t in (b, o))
        out[f"F2_{eng}_noisy_or_failed_share"] = noisy / total if total else None
        out[f"F2_{eng}_over_25_percent"] = bool(total) and noisy / total > 0.25
    for mon in pc.PRIMARY:
        bad = sum(1 for p in tm.programs if not progs.get(p, {}).get("monitors", {}).get(mon, {}).get("ok"))
        out[f"F3_{mon}_correctness_failures"] = bad
        out[f"F3_{mon}_over_25_percent"] = bad / len(tm.programs) > 0.25
    bad_controls = {m: sum(1 for p in tm.programs if progs.get(p, {}).get("monitors", {}).get(m, {}).get("ok")
                           and not progs.get(p, {}).get("controls", {}).get(m, {}).get("ok")) for m in pc.PER_SITE}
    out["F4_control_check_failures"] = bad_controls
    out["F4_m3_not_reported"] = any(v / len(tm.programs) > 0.25 for v in bad_controls.values())
    out["cell_seconds"] = progress_seconds
    out["F5_over_budget"] = progress_seconds > BUDGET_SECONDS
    return out


def quality(tm, cells_run, progress):
    out = {}
    for tier in pc.TIERS:
        keys = [k for k in cells_run if k[0] == tier]
        reasons = [tm.reason[k] for k in keys]
        drifts = [d for (t, _), d in tm.drift.items() if t == tier and d]
        out[tier] = {"cells": len(keys), "ok_first": reasons.count("ok"), "ok_after_retry": reasons.count("retry"),
                     "noisy": reasons.count("noisy"), "failed": reasons.count("failed"),
                     "drift_median": statistics.median(drifts) if drifts else None,
                     "drift_max": max(drifts) if drifts else None, "drift_over_1.10": sum(d > 1.10 for d in drifts)}
    out["attempts"] = len(progress)
    out["retries"] = sum(1 for r in progress if r["attempt"] == 1)
    return out


def endpoints(cohort_name, time_run, correct_path, out_path):
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    if cohort_name == "eval":
        problems = pc.seal_problems()
        if problems:
            sys.exit("refusing to analyse the evaluation cohort: " + "; ".join(problems))
    plan = read_json(os.path.join(time_run, "plan.json"))
    if plan["cohort"] != cohort_name or plan["kind"] != "time":
        sys.exit(f"{time_run} is not a {cohort_name} timing run")
    correct = read_json(correct_path)
    if correct["cohort"] != cohort_name:
        sys.exit(f"{correct_path} is not a {cohort_name} correctness summary")
    programs = plan["programs"]
    cells_run = load_time_run(time_run)
    progress = read_progress(time_run)
    tm = Timing(cells_run, programs)
    ok_pair, ok_control, ok_dense = correctness_flags(correct)
    main = primary_cells(tm, ok_pair)
    labels = label_cells(main)
    seconds = sum(r["seconds"] or 0 for r in progress)
    out = {
        "label": "actual local execution" + (", development slice; design data, not evidence" if cohort_name == "dev" else ""),
        "cohort": cohort_name, "programs": programs, "time_run": time_run,
        "correct": {"path": correct_path, "sha256": pc.sha256(correct_path)},
        "seal_sha256": pc.sha256(pc.SEAL) if os.path.exists(pc.SEAL) else None,
        "settings": {"seed": pc.SEED, "resamples": pc.RESAMPLES, "warmup": pc.WARMUP, "runs": pc.RUNS,
                     "spread_limit": pc.SPREAD_LIMIT, "ro_floor": pc.RO_FLOOR, "g_floor": pc.G_FLOOR,
                     "margin": pc.MARGIN, "alpha": pc.ALPHA, "min_usable": pc.MIN_USABLE,
                     "min_discordant": pc.MIN_DISCORDANT, "max_opt_free": pc.MAX_OPT_FREE},
        "quality": quality(tm, cells_run, progress),
        "failure_conditions": failure_conditions(tm, correct, seconds),
        "primary": {"cells": {n: {**c, **labels[n]} for n, c in main.items()}, "engine_reading": engine_reading(labels)},
        "m1": m1_contrast(tm, ok_pair),
        "m3": m3_control(tm, ok_pair, ok_control),
        "secondary": secondary(tm, ok_pair, ok_control, ok_dense),
        "sensitivity": sensitivity(tm, cells_run, programs, ok_pair, main),
    }
    if cohort_name == "dev":
        out["design"] = {"projections_to_24_programs": projections(main),
                         "cell_seconds_this_run": seconds, "projected_eval_cell_seconds": seconds * 24 / 5}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    for n in main:
        c = out["primary"]["cells"][n]
        ci = c.get("ci95") or [None, None]
        print(f"{n:24s} n={c['n']:2d} K={c['K'] if c['K'] is None else round(c['K'], 3)} "
              f"ci={[None if v is None else round(v, 3) for v in ci]} {c['label']} ({c['reason']})")
    for eng, r in out["primary"]["engine_reading"].items():
        print(eng, r["reading"])
    return 0


def by_pair(lines):
    out = {}
    for ln in lines:
        if ln["attempt"] == 0:
            out.setdefault((ln["program"], ln["variant"]), {})[ln["tier"]] = ln
    return out


def cell_ok(ln):
    if not ln or ln.get("returncode") not in (0, None) or ln.get("timed_out") or not ln.get("out"):
        return False
    return valid_tool_output(read_json(ln["out"]))


def report_flags(pairs, variant):
    tiers = pairs.get(variant, {})
    hashes = {t: tiers[t].get("stdout_sha256") for t in pc.TIERS if t in tiers}
    return {"all_tiers": set(hashes) == set(pc.TIERS),
            "exit_ok": all(cell_ok(tiers.get(t)) for t in pc.TIERS),
            "identical_across_tiers": len(set(hashes.values())) == 1 and None not in hashes.values(),
            "nonempty": all((tiers[t].get("stdout_bytes") or 0) > 0 for t in tiers)}, hashes


def memory_record(ln):
    return read_json(ln["out"]) if ln and ln.get("out") else None


def dense_counters_match(whamm, dense):
    if len(whamm) != len(dense):
        return False
    n = len(whamm) // 32
    counters_w = [struct.unpack_from("<I", whamm, 28 + 32 * i)[0] for i in range(n)]
    counters_d = [struct.unpack_from("<I", dense, 28 + 4 * i)[0] for i in range(n)]
    rest_w = bytearray(whamm)
    for i in range(n):
        rest_w[28 + 32 * i:32 + 32 * i] = bytes(4)
    rest_d = bytearray(dense)
    rest_d[28:28 + 4 * n] = bytes(4 * n)
    return counters_w == counters_d and not any(rest_w) and not any(rest_d)


def correct_summary(cohort_name, correct_run, memory_run, out_path):
    if os.path.exists(out_path):
        sys.exit(f"{out_path} exists; results are never overwritten")
    if cohort_name == "eval":
        problems = pc.seal_problems()
        if problems:
            sys.exit("refusing to analyse the evaluation cohort: " + "; ".join(problems))
    plans = [read_json(os.path.join(d, "plan.json")) for d in (correct_run, memory_run)]
    if [p["kind"] for p in plans] != ["correct", "memory"] or {p["cohort"] for p in plans} != {cohort_name}:
        sys.exit("expected a correctness run and a memory run of the same cohort")
    rep = by_pair(read_progress(correct_run))
    mem = by_pair(read_progress(memory_run))
    scratch = os.path.join("private/scratch", os.path.basename(os.path.normpath(memory_run)))
    programs, passed = {}, True
    for p in plans[0]["programs"]:
        pairs_r = {v: t for (q, v), t in rep.items() if q == p}
        pairs_m = {v: t for (q, v), t in mem.items() if q == p}
        base_r, _ = report_flags(pairs_r, "base")
        base_mem = {t: memory_record(pairs_m.get("base", {}).get(t)) for t in pc.TIERS}
        base_stdout = {t: (pairs_m.get("base", {}).get(t) or {}).get("stdout_sha256") for t in pc.TIERS}
        base_ok = (base_r["all_tiers"] and base_r["exit_ok"] and base_r["identical_across_tiers"]
                   and all(cell_ok(pairs_m.get("base", {}).get(t)) for t in pc.TIERS))
        app_mem = {t: (base_mem[t] or {}).get("memories", {}).get("memory", {}).get("sha256") for t in pc.TIERS}

        def noreport_flags(variant):
            tiers = pairs_m.get(variant, {})
            recs = {t: memory_record(tiers.get(t)) for t in pc.TIERS}
            return {"exit_ok": all(cell_ok(tiers.get(t)) for t in pc.TIERS),
                    "output_equals_uninstrumented": all((tiers.get(t) or {}).get("stdout_sha256") == base_stdout[t]
                                                         and base_stdout[t] for t in pc.TIERS),
                    "program_memory_equals_uninstrumented": all(
                        (recs[t] or {}).get("memories", {}).get("memory", {}).get("sha256") == app_mem[t] and app_mem[t]
                        for t in pc.TIERS)}, recs

        monitors = {}
        for m in pc.MONITORS:
            flags_r, _ = report_flags(pairs_r, f"{m}-report")
            flags_m, _ = noreport_flags(f"{m}-noreport")
            entry = {**{f"report_{k}": v for k, v in flags_r.items()}, **flags_m}
            entry["ok"] = all(entry.values())
            monitors[m] = entry
        controls = {}
        for m in pc.PER_SITE:
            flags_r, hashes_min = report_flags(pairs_r, f"{m}-min-report")
            _, hashes_whamm = report_flags(pairs_r, f"{m}-report")
            flags_m, _ = noreport_flags(f"{m}-min-noreport")
            fx, recs_x = noreport_flags(f"{m}-x-noreport")
            fmx, recs_mx = noreport_flags(f"{m}-min-x-noreport")
            same_probe = all(recs_x[t] and recs_mx[t] and
                             {k: v for k, v in recs_x[t]["memories"].items() if k != "memory"} ==
                             {k: v for k, v in recs_mx[t]["memories"].items() if k != "memory"} and
                             len(recs_x[t]["memories"]) > 1 for t in pc.TIERS)
            entry = {**{f"report_{k}": v for k, v in flags_r.items()},
                     "report_equals_whamm_report": all(hashes_min.get(t) == hashes_whamm.get(t) and hashes_min.get(t)
                                                       for t in pc.TIERS),
                     **flags_m, "export_variants_ok": all(fx.values()) and all(fmx.values()),
                     "probe_memory_identical_to_whamm": same_probe}
            entry["ok"] = all(entry.values())
            controls[m] = entry
        flags_d, _ = noreport_flags("hotness-dense-noreport")
        fdx, recs_dx = noreport_flags("hotness-dense-x-noreport")
        _, recs_hx = noreport_flags("hotness-x-noreport")
        counters_ok = True
        for t in pc.TIERS:
            if not (recs_dx[t] and recs_hx[t]):
                counters_ok = False
                continue
            for name, info in recs_hx[t]["memories"].items():
                if name == "memory":
                    continue
                other = recs_dx[t]["memories"].get(name)
                if other == info:
                    continue
                paths = [os.path.join(scratch, t, p, v, f"{name}.bin.gz") for v in ("hotness-x-noreport", "hotness-dense-x-noreport")]
                if not all(os.path.exists(x) for x in paths):
                    counters_ok = False
                    continue
                with gzip.open(paths[0]) as a, gzip.open(paths[1]) as b:
                    counters_ok &= dense_counters_match(a.read(), b.read())
        dense = {**flags_d, "export_variants_ok": all(fdx.values()), "same_counters_as_whamm": counters_ok}
        dense["ok"] = all(dense.values())
        programs[p] = {"base_ok": base_ok, "base_output_identical_across_tiers": base_r["identical_across_tiers"],
                       "monitors": monitors, "controls": controls, "dense": dense}
        passed &= base_ok and all(e["ok"] for e in monitors.values()) and all(e["ok"] for e in controls.values()) and dense["ok"]
    seconds = {d: sum(ln["seconds"] or 0 for ln in read_progress(d)) for d in (correct_run, memory_run)}
    out = {"cohort": cohort_name, "correct_run": correct_run, "memory_run": memory_run, "programs": programs,
           "cell_seconds": seconds,
           "counts": {"programs": len(programs),
                      "monitor_pairs_ok": sum(e["ok"] for v in programs.values() for e in v["monitors"].values()),
                      "monitor_pairs": sum(len(v["monitors"]) for v in programs.values()),
                      "control_pairs_ok": sum(e["ok"] for v in programs.values() for e in v["controls"].values()),
                      "control_pairs": sum(len(v["controls"]) for v in programs.values()),
                      "dense_ok": sum(v["dense"]["ok"] for v in programs.values())},
           "passed": passed}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps(out["counts"]), "passed:", passed)
    return 0 if passed else 1


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[1] not in ("correct", "endpoints") or sys.argv[2] not in ("dev", "eval"):
        sys.exit(__doc__)
    os.chdir(pc.PKG)
    fn = correct_summary if sys.argv[1] == "correct" else endpoints
    sys.exit(fn(*sys.argv[2:]))

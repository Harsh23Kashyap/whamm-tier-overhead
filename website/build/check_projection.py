"""Check website/dist/data.json against its sources and the page text against claims.json. Exit 1 on any difference.

Usage: python3 build/check_projection.py [--dist DIR]   (DIR defaults to website/dist)

It imports nothing from scripts/: every per-program value is recomputed here from the raw timing
cells, results/extension/correct.json and the rules in PROTOCOL.md, then compared with data.json
and with the sealed results/extension/analysis.json. It also checks that every number in the
page's static text and in the TypeScript string literals is a claim display value or listed in
website/claims-allow.txt, and that the claims marked methods_and_limits_only appear only under Methods and limits.
"""
import hashlib
import html
import json
import math
import os
import re
import statistics
import sys

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PKG = os.path.dirname(WEB)
DIST = os.path.abspath(sys.argv[sys.argv.index("--dist") + 1]) if "--dist" in sys.argv else os.path.join(WEB, "dist")
ENGINES = {"wasmtime": ("winch", "cranelift"), "v8": ("liftoff", "turbofan")}
PRIMARY = ["icount", "imix", "hotness", "instr-coverage"]
PER_SITE = ["hotness", "instr-coverage"]
BASES = ["base", "base-mid", "base-post"]
RUNS, SPREAD, RO_FLOOR, G_FLOOR = 7, 0.05, 1.25, 1.05
NUMBER = re.compile(r"(?<![\w.#-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%)?(?![\w-])")
SENSITIVE_SECTION = "limits"

problems = []


def fail(msg):
    problems.append(msg)


def read(rel):
    with open(os.path.join(PKG, rel)) as f:
        return json.load(f)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def near(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def gm(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def spread(runs):
    m = statistics.median(runs)
    return 1.4826 * statistics.median([abs(x - m) for x in runs]) / m


def cell_files(tier, program, variant):
    root = os.path.join(PKG, "results/extension/eval-time-1/cells", tier, program)
    first = os.path.join(root, f"{variant}.json")
    retry = os.path.join(root, f"{variant}.retry.json")
    load = lambda p: json.load(open(p)) if os.path.exists(p) else None
    return load(first), load(retry)


def choose(first, retry):
    """PROTOCOL.md, Timing: a cell counts with its first attempt or its one retry when the robust spread is at most 5%."""
    good = lambda r: r is not None and r.get("exit_codes") == [0] and not r.get("errors")
    if first is None:
        return "missing", None
    for name, rec in (("ok", first), ("retry", retry)):
        runs = (rec or {}).get("run_ns") or []
        if good(rec) and len(runs) == RUNS and spread(runs) <= SPREAD:
            return name, runs
    return ("failed" if not good(first) and not good(retry) else "noisy"), None


def number_tokens(text):
    return [f"{m.group(1).replace(',', '')}.{m.group(2)}" if m.group(2) else m.group(1).replace(",", "") for m in NUMBER.finditer(text)]


def visible_text(raw):
    raw = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<!--.*?-->", " ", raw)
    return html.unescape(re.sub(r"<[^>]+>", " ", raw))


def check_runs_and_cases(data, analysis, rerun_an, correct):
    progs = correct["programs"]
    ok_pair = lambda p, m: bool(progs.get(p) and progs[p]["base_ok"] and progs[p]["monitors"].get(m, {}).get("ok"))
    ok_control = lambda p, m: bool(progs.get(p) and progs[p]["controls"].get(m, {}).get("ok"))
    variants = data["variants"]
    medians, runs_used = {}, {}
    for tier in data["runs"]:
        for p, row in data["runs"][tier].items():
            for v, entry in zip(variants, row):
                first, retry = cell_files(tier, p, v)
                reason, used = choose(first, retry)
                median = statistics.median(used) if used else None
                expect = [reason, median, (first or {}).get("run_ns"), retry.get("run_ns") if retry else None]
                for part, got, want in zip(("attempt", "median", "first attempt's runs", "retry's runs"), entry, expect):
                    if got != want:
                        fail(f"runs {tier}/{p}/{v}: {part} in data.json differs from the cell files")
                medians[(tier, p, v)] = median
                runs_used[(tier, p, v)] = used
    tu = {}
    for tier, row in data["tu"].items():
        for p, value in row.items():
            vals = [medians[(tier, p, b)] for b in BASES if medians[(tier, p, b)]]
            tu[(tier, p)] = gm(vals) if len(vals) >= 2 else None
            if not near(value, tu[(tier, p)]):
                fail(f"tu {tier}/{p}: {value} against {tu[(tier, p)]}")

    def ro(tier, p, key):
        t, u = medians.get((tier, p, f"{key}-noreport")), tu.get((tier, p))
        return t / u if t and u else None

    def ks(eng, key, ok):
        b, o = ENGINES[eng]
        xs, excluded = {}, {}
        for p in data["programs"]:
            if not ok(p):
                excluded[p] = "correctness"
                continue
            if ro(b, p, key) is None or ro(o, p, key) is None:
                t = b if ro(b, p, key) is None else o
                excluded[p] = "uninstrumented cells" if not tu.get((t, p)) else choose(*cell_files(t, p, f"{key}-noreport"))[0]
                continue
            rb, rop = ro(b, p, key), ro(o, p, key)
            if rb < RO_FLOOR:
                excluded[p] = f"RO on {b} below {RO_FLOOR}"
            elif rop <= 1:
                excluded[p] = f"RO on {o} at or below 1"
            else:
                xs[p] = math.log((rop - 1) / (rb - 1))
        return xs, excluded

    def envelope(eng, p, key):
        out = {}
        for t in ENGINES[eng]:
            bases = [runs_used[(t, p, b)] for b in BASES if runs_used[(t, p, b)]]
            mon = runs_used[(t, p, f"{key}-noreport")]
            if len(bases) < 2 or not mon:
                return None
            out[t] = (gm([min(r) for r in bases]), gm([max(r) for r in bases]), min(mon), max(mon))
        b, o = ENGINES[eng]
        rb_hi, rb_lo = out[b][3] / out[b][0] - 1, out[b][2] / out[b][1] - 1
        ro_hi, ro_lo = out[o][3] / out[o][0] - 1, out[o][2] / out[o][1] - 1
        return [ro_lo / rb_hi if rb_hi > 0 else -math.inf, ro_hi / rb_lo if rb_lo > 0 else math.inf]

    for eng in ENGINES:
        b, o = ENGINES[eng]
        for mon in PRIMARY:
            name = f"{eng}/{mon}"
            sealed, rsealed = analysis["primary"]["cells"][name], rerun_an["primary"]["cells"][name]
            xs, excluded = ks(eng, mon, lambda p, m=mon: ok_pair(p, m))
            if set(xs) != set(sealed["log_k"]) or not all(near(xs[p], sealed["log_k"][p]) for p in xs):
                fail(f"{name}: recomputed log k differs from analysis.json")
            if excluded != sealed["excluded"]:
                fail(f"{name}: exclusions {excluded} against analysis.json {sealed['excluded']}")
            if xs and not near(math.exp(statistics.mean(xs.values())), sealed["K"]):
                fail(f"{name}: K differs from analysis.json")
            lower = higher = 0
            for p in data["programs"]:
                row = data["cases"][name][p]
                env = envelope(eng, p, mon) if p in xs else None
                move = None if p not in xs else "lower" if env and env[1] < 1 else "higher" if env and env[0] > 1 else "noise"
                lower += move == "lower"
                higher += move == "higher"
                checks = [("ro_base", row["ro_base"], ro(b, p, mon)), ("ro_opt", row["ro_opt"], ro(o, p, mon)), ("log_k", row["log_k"], xs.get(p)),
                          ("rerun_log_k", row["rerun_log_k"], rsealed["log_k"].get(p))]
                for field, got, want in checks:
                    if not near(got, want):
                        fail(f"{name}/{p} {field}: {got} against {want}")
                if (row["envelope"] is None) != (env is None) or (env and not all(near(a, c) for a, c in zip(row["envelope"], env))):
                    fail(f"{name}/{p} envelope: {row['envelope']} against {env}")
                if row["move"] != move or row["excluded"] != excluded.get(p) or row["rerun_excluded"] != rsealed["excluded"].get(p):
                    fail(f"{name}/{p}: movement or exclusion differs")
            if (lower, higher) != (sealed["discordant_lower"], sealed["discordant_higher"]):
                fail(f"{name}: {lower} lower and {higher} higher against analysis.json")
            if mon not in PER_SITE:
                if data["control"].get(name) is not None:
                    fail(f"{name}: a global counter has no control")
                continue
            km, excluded_min = ks(eng, f"{mon}-min", lambda p, m=mon: ok_pair(p, m) and ok_control(p, m))
            if not near(math.exp(statistics.mean(km.values())), analysis["m3"]["tier_scaling"][name]["K_min"]):
                fail(f"{name}: minimal-probe K differs from analysis.json")
            for t in (b, o):
                gs = {}
                for p in data["programs"]:
                    u, w, mn = tu.get((t, p)), medians[(t, p, f"{mon}-noreport")], medians[(t, p, f"{mon}-min-noreport")]
                    if ok_pair(p, mon) and ok_control(p, mon) and u and w and mn and w / u >= G_FLOOR and mn / u >= G_FLOOR:
                        gs[p] = math.log((w - u) / (mn - u))
                    if not near(data["control"][name][p]["log_g"][t], gs.get(p)):
                        fail(f"{name}/{p} log G on {t} differs")
                if not near(math.exp(statistics.mean(gs.values())), analysis["m3"]["G"][f"{mon}/{t}"]["G"]):
                    fail(f"{mon}/{t}: G differs from analysis.json")
            for p in data["programs"]:
                row = data["control"][name][p]
                if not near(row["log_k_min"], km.get(p)) or row["excluded_min"] != excluded_min.get(p):
                    fail(f"{name}/{p}: minimal-probe k differs")


def check_cells(data, analysis, rerun_an, claims):
    for name, cell in data["cells"].items():
        for run, an in (("first", analysis), ("rerun", rerun_an)):
            c = an["primary"]["cells"][name]
            want = {"K": c["K"], "n": c["n"], "label": c["label"], "reason": c["reason"], "discordant": [c["discordant_lower"], c["discordant_higher"]]}
            got = cell[run]
            if any(got[k] != v for k, v in want.items() if k not in ("K",)) or not near(got["K"], c["K"]) \
                    or not all(near(a, b) for a, b in zip(got["ci95"], c["ci95"])) or not near(got["sign_test_p"], c["sign_test_p"]):
                fail(f"{name} {run}: cell summary differs from its analysis file")
        shown = cell["shown"]
        pairs = [("K", [shown["K"]], [cell["first"]["K"]]), ("ci", shown["ci"], cell["first"]["ci95"])]
        if "rerun_K" in shown:
            pairs += [("rerun_K", [shown["rerun_K"]], [cell["rerun"]["K"]]), ("rerun_ci", shown["rerun_ci"], cell["rerun"]["ci95"])]
        for key, shown_pairs, numbers in pairs:
            for (cid, value), x in zip(shown_pairs, numbers):
                if value not in claims[cid]["display_values"]:
                    fail(f"{name} {key}: {value} is not a display value of {cid}")
                if f"{x:.2f}" != value:
                    fail(f"{name} {key}: {value} does not equal the sealed {x:.4f} at two decimals")
        if cell["label_matched"] != (cell["first"]["label"] == cell["rerun"]["label"]):
            fail(f"{name}: label_matched is wrong")


def check_text(claims):
    backed = {t for c in claims.values() for v in c["display_values"] for t in number_tokens(str(v))}
    allowed = {line.strip() for line in open(os.path.join(WEB, "claims-allow.txt")) if line.strip() and not line.startswith("#")}
    ok = backed | allowed
    for page in ("index.html", "404.html"):
        for tok in number_tokens(visible_text(open(os.path.join(DIST, page), encoding="utf-8").read())):
            if tok not in ok:
                fail(f"{page}: number {tok} is not a claim display value or in claims-allow.txt")
    literal = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`")
    for name in sorted(os.listdir(os.path.join(WEB, "src"))):
        if not name.endswith(".ts"):
            continue
        code = open(os.path.join(WEB, "src", name), encoding="utf-8").read()
        code = re.sub(r"(?m)^\s*//.*$", "", code)
        for m in literal.finditer(code):
            text = re.sub(r"\$\{[^}]*\}", " ", m.group(0)[1:-1])
            if re.search(r"<\w|^[#.\[(]|://|\bvar\(|\bscale[XY]\(|cubic-bezier|prefers-|^\d[\d .]*$", text):
                continue  # markup, CSS, selectors, URLs and SVG geometry are never shown as text
            for tok in number_tokens(text):
                if tok not in ok:
                    fail(f"src/{name}: string literal {m.group(0)[:60]!r} shows number {tok}")
    index = open(os.path.join(DIST, "index.html"), encoding="utf-8").read()
    used = re.findall(r'data-claim="(C\d+)"', index)
    for cid in used:
        if cid not in claims:
            fail(f"index.html: claim slot {cid} has no claim")
    limits = re.search(r'<section id="limits".*?</section>', index, re.S).group(0)
    for cid, c in claims.items():
        if c.get("methods_and_limits_only"):
            outside = index.replace(limits, "")
            if f'data-claim="{cid}"' not in limits or f'data-claim="{cid}"' in outside:
                fail(f"claim {cid} is marked methods_and_limits_only and must appear only under Methods and limits")


def main():
    data = json.load(open(os.path.join(DIST, "data.json")))
    public = os.path.join(WEB, "public", "data.json")
    if "--dist" not in sys.argv and sha256(public) != sha256(os.path.join(DIST, "data.json")):
        fail("dist/data.json differs from public/data.json")
    body = {k: v for k, v in data.items() if k != "data_sha256"}
    if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != data["data_sha256"]:
        fail("data_sha256 does not match the data")
    for rel, digest in data["sources"].items():
        if sha256(os.path.join(PKG, rel)) != digest:
            fail(f"source {rel} changed after the projection")
    claims = {c["id"]: c for c in read("claims.json")["claims"]}
    if [c["id"] for c in data["claims"]] != list(claims):
        fail("claims in data.json are not the claims of claims.json in order")
    for c in data["claims"]:
        src = claims.get(c["id"], {})
        for key in ("text", "display_values", "label", "placement", "rerun", "evidence"):
            if c.get(key) != src.get(key):
                fail(f"claim {c['id']}: {key} differs from claims.json")
        if c["affected"] != bool(src.get("affected_by_rerun_non_match")) or c["methods_only"] != bool(src.get("methods_and_limits_only")):
            fail(f"claim {c['id']}: rerun or placement flag differs from claims.json")
    analysis, rerun_an = read("results/extension/analysis.json"), read("results/rerun-1/analysis.json")
    if data["programs"] != analysis["programs"]:
        fail("program order differs from analysis.json")
    check_runs_and_cases(data, analysis, rerun_an, read("results/extension/correct.json"))
    check_cells(data, analysis, rerun_an, claims)
    rows = {p: r["log_k"] for p, r in data["cases"]["v8/hotness"].items() if r["log_k"] is not None}
    order = sorted(rows, key=rows.get)
    if data["default_case"]["program"] != order[len(order) // 2]:
        fail("the saved case is not the median program of the V8 hotness cell")
    check_text(claims)
    for p in problems:
        print("FAIL", p)
    counted = sum(len(r) for t in data["runs"].values() for r in t.values())
    print(f"checked {counted} timing cells, {sum(len(v) for v in data['cases'].values())} case rows, {len(data['claims'])} claims")
    print("projection check", "FAIL" if problems else "PASS")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

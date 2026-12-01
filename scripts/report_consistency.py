"""Cross-check monitor reports against each other for one tier of a correctness run.

Three monitors count the same events in different ways: icount keeps one global
counter, hotness one counter per instruction site, and imix one counter per
opcode category. Their totals must agree for each program. instr-coverage must
mark a subset of the sites hotness lists. Reports are read from the captured
stdout of a correctness run.

Usage: python3 scripts/report_consistency.py <stdout_dir_for_one_tier> <out.json>
"""
import json
import os
import sys

DEV = ["gesummv", "trmm", "syr2k", "adi", "lu"]


def rows(path):
    with open(path) as f:
        lines = [ln.rstrip("\n") for ln in f]
    header = next(i for i, ln in enumerate(lines) if ln.startswith("id, id_type"))
    out = []
    for ln in lines[header + 1:]:
        if not ln.strip() or ln.startswith("="):
            continue
        parts = [p.strip() for p in ln.split(",")]
        out.append(parts)
    return out


def value(parts):
    v = parts[-1]
    return 1 if v == "true" else 0 if v == "false" else int(v)


def main(stdout_dir, out_path):
    result = {"stdout_dir": stdout_dir, "programs": {}}
    ok_all = True
    for p in DEV:
        icount = sum(value(r) for r in rows(os.path.join(stdout_dir, p, "icount-report.txt")))
        hot = rows(os.path.join(stdout_dir, p, "hotness-report.txt"))
        imix = sum(value(r) for r in rows(os.path.join(stdout_dir, p, "imix-report.txt")))
        cov = rows(os.path.join(stdout_dir, p, "instr-coverage-report.txt"))
        hot_total = sum(value(r) for r in hot)
        hot_sites = {(r[7], r[8]) for r in hot}
        cov_sites = {(r[7], r[8]) for r in cov}
        reached = sum(value(r) for r in cov)
        executed_sites = sum(1 for r in hot if value(r) > 0)
        entry = {"icount": icount, "hotness_total": hot_total, "imix_total": imix,
                 "hotness_sites": len(hot_sites), "instr_coverage_sites": len(cov_sites),
                 "hotness_sites_executed": executed_sites, "instr_coverage_reached": reached}
        entry["icount_equals_hotness"] = icount == hot_total
        entry["icount_equals_imix"] = icount == imix
        entry["coverage_sites_subset_of_hotness_sites"] = cov_sites <= hot_sites
        ok = entry["icount_equals_hotness"] and entry["icount_equals_imix"] and entry["coverage_sites_subset_of_hotness_sites"]
        entry["ok"] = ok
        ok_all &= ok
        result["programs"][p] = entry
        print(p, entry)
    result["passed"] = ok_all
    with open(out_path, "x") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    return 0 if ok_all else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))

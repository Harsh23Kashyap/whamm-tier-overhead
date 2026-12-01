"""Check a correctness run: identical output across tiers and against the uninstrumented program.

For every program and variant, the captured stdout (report plus the program's own
output) must have the same sha256 on every tier, and every cell must exit 0. A
`--no-report` module must print exactly what the uninstrumented program prints on
the same tier, and a full module must print a report.

Usage: python3 scripts/check_correct.py <out.json> <run_dir> [<run_dir> ...]
"""
import json
import os
import sys
from collections import defaultdict


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    out_path, run_dirs = argv[0], argv[1:]
    lines = []
    for d in run_dirs:
        with open(os.path.join(d, "progress.jsonl")) as f:
            lines += [json.loads(x) for x in f if x.strip()]
    by_pair = defaultdict(dict)
    for ln in lines:
        by_pair[(ln["program"], ln["variant"])][ln["tier"]] = ln
    checks, failed = [], []
    for (program, variant), tiers in sorted(by_pair.items()):
        hashes = {t: v.get("stdout_sha256") for t, v in tiers.items()}
        rcs = {t: v["returncode"] for t, v in tiers.items()}
        same = len(set(hashes.values())) == 1 and None not in hashes.values()
        ok = same and set(rcs.values()) == {0}
        entry = {"program": program, "variant": variant, "tiers": sorted(tiers),
                 "identical_across_tiers": same, "exit_ok": set(rcs.values()) == {0},
                 "stdout_lines": sorted({v.get("stdout_lines") for v in tiers.values()}, key=str),
                 "stdout_bytes": sorted({v.get("stdout_bytes") for v in tiers.values()}, key=str)}
        if variant.endswith("-noreport"):
            base = by_pair.get((program, "base"), {})
            matches = all(base.get(t, {}).get("stdout_sha256") == h for t, h in hashes.items())
            entry["matches_uninstrumented_output"] = matches
            ok = ok and matches
        if variant.endswith("-report"):
            has_report = all((v.get("stdout_bytes") or 0) > 0 for v in tiers.values())
            entry["prints_report"] = has_report
            ok = ok and has_report
        entry["ok"] = ok
        checks.append(entry)
        if not ok:
            failed.append(f"{program} {variant}")
    out = {"runs": run_dirs, "pairs": len(checks), "failed": failed, "passed": not failed, "checks": checks}
    with open(out_path, "x") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(f"{len(checks) - len(failed)} of {len(checks)} program and variant pairs passed")
    for x in failed:
        print("FAILED", x)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

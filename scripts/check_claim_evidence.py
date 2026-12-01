"""Check claims.json: every evidence pointer resolves, every display value appears in its claim's
text, and no claim affected by the rerun non-match is labelled fresh reproduced.

Pointers are a path, optionally followed by #/json/pointer (RFC 6901) for JSON files or
#Heading for Markdown files. Prints each resolved JSON value, truncated.

Usage: python3 scripts/check_claim_evidence.py [claims.json]
"""
import json
import os
import re
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOCAB = {"proposed", "unrun", "authored diagnostic", "released-output replay", "actual local execution",
         "locally frozen", "separately implemented local validation", "clean rerun", "fresh reproduced",
         "locally QA checked", "awaiting personal execution", "awaiting deployment"}
# The same number pattern the toolkit's claims scan uses on built pages.
NUMBER = re.compile(r"(?<![\w.#-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%)?(?![\w-])")


def tokens(text):
    return [f"{m.group(1).replace(',', '')}.{m.group(2)}" if m.group(2) else m.group(1).replace(",", "")
            for m in NUMBER.finditer(text)]


def resolve(ref):
    path, _, frag = ref.partition("#")
    full = os.path.join(PKG, path)
    if not os.path.exists(full):
        return False, "file not found"
    if not frag:
        return True, "exists"
    if path.endswith(".md"):
        text = open(full, encoding="utf-8").read()
        ok = re.search(rf"^#+\s*{re.escape(frag)}\s*$", text, re.M) is not None
        return ok, "heading found" if ok else "heading not found"
    node = json.load(open(full))
    for part in frag.lstrip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            if not part.isdigit() or int(part) >= len(node):
                return False, f"no index {part}"
            node = node[int(part)]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return False, f"no key {part}"
    return True, json.dumps(node)[:100]


def main(claims_path):
    doc = json.load(open(claims_path))
    problems = []
    disposition = os.path.join(PKG, "results", "rerun-disposition.json")
    affected = set(json.load(open(disposition)).get("affected_claims", [])) if os.path.exists(disposition) else set()
    for c in doc["claims"]:
        cid = c.get("id")
        if c.get("label") not in VOCAB:
            problems.append(f"{cid}: label '{c.get('label')}' is not in the evidence vocabulary")
        if cid in affected and "fresh reproduced" in c.get("label", ""):
            problems.append(f"{cid}: affected by the rerun non-match but labelled fresh reproduced")
        if bool(c.get("affected_by_rerun_non_match")) != (cid in affected):
            problems.append(f"{cid}: affected flag disagrees with results/rerun-disposition.json")
        text_tokens = set(tokens(c.get("text", "")))
        for value in c.get("display_values", []):
            missing = [t for t in tokens(value) if t not in text_tokens]
            if missing:
                problems.append(f"{cid}: display value {value} not in the claim text")
        for ref in c.get("evidence", []):
            ok, detail = resolve(ref)
            print(f"{cid:4s} {'ok ' if ok else 'BAD'} {ref}  {detail}")
            if not ok:
                problems.append(f"{cid}: {ref}: {detail}")
    for p in problems:
        print("PROBLEM", p)
    print(f"{len(doc['claims'])} claims, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(PKG, "claims.json")))

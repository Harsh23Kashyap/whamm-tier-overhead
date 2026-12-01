"""Planted-corruption test for build/check_projection.py: the built site passes, and each corrupted copy fails.

Usage: python3 website/tools/test_check_projection.py   (after npm run build)
Each corruption is planted in a temporary copy of website/dist, which is removed afterwards.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = os.path.join(WEB, "build", "check_projection.py")


def run(dist):
    return subprocess.run([sys.executable, CHECK, "--dist", dist], capture_output=True, text=True)


def rehash(data):
    body = {k: v for k, v in data.items() if k != "data_sha256"}
    data["data_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def edit_data(fn, keep_hash=False):
    def plant(dist):
        path = os.path.join(dist, "data.json")
        data = json.load(open(path))
        fn(data)
        if not keep_hash:
            rehash(data)
        json.dump(data, open(path, "w"), sort_keys=True, separators=(",", ":"))
    return plant


def edit_html(old, new):
    def plant(dist):
        path = os.path.join(dist, "index.html")
        text = open(path, encoding="utf-8").read()
        assert old in text, old
        open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    return plant


def bump_run(data):
    data["runs"]["liftoff"]["durbin"][0][2][0] += 1


CORRUPTIONS = {
    "one saved run changed by 1 ns": edit_data(bump_run),
    "one program's k changed": edit_data(lambda d: d["cases"]["v8/hotness"]["durbin"].update(log_k=d["cases"]["v8/hotness"]["durbin"]["log_k"] + 1e-6)),
    "a movement class flipped": edit_data(lambda d: d["cases"]["wasmtime/hotness"]["2mm"].update(move="higher" if d["cases"]["wasmtime/hotness"]["2mm"]["move"] != "higher" else "lower")),
    "a claim sentence edited": edit_data(lambda d: d["claims"][2].update(text=d["claims"][2]["text"].replace("0.30", "0.31"))),
    "a shown K not in its claim": edit_data(lambda d: d["cells"]["v8/icount"]["shown"].update(K=["C3", "0.31"])),
    "rerun label made to match": edit_data(lambda d: d["cells"]["wasmtime/instr-coverage"].update(label_matched=True)),
    "data sha256 left stale": edit_data(lambda d: d["tu"]["winch"].update({"2mm": d["tu"]["winch"]["2mm"] * 1.01}), keep_hash=True),
    "an unbacked number in the page text": edit_html("In wasmtime the four cells", "In wasmtime 17 of the four cells"),
    "a methods-only claim moved to the first screen": edit_html('<div class="slot" data-claim="C8"></div>', '<div class="slot" data-claim="C7"></div>'),
    "a claim slot with no claim": edit_html('data-claim="C21"', 'data-claim="C77"'),
}


def main():
    clean = run(os.path.join(WEB, "dist"))
    failures = 0
    ok = clean.returncode == 0
    print(("ok  " if ok else "FAIL") + " the built site passes")
    failures += not ok
    for name, plant in CORRUPTIONS.items():
        with tempfile.TemporaryDirectory(dir=WEB) as tmp:
            dist = os.path.join(tmp, "dist")
            shutil.copytree(os.path.join(WEB, "dist"), dist)
            plant(dist)
            res = run(dist)
            first = next((line for line in res.stdout.splitlines() if line.startswith("FAIL")), "")
            ok = res.returncode == 1 and first
            print(("ok  " if ok else "FAIL") + f" corruption rejected: {name}", f"({first[5:120]})" if first else "")
            failures += not ok
    print("projection checker test", "FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

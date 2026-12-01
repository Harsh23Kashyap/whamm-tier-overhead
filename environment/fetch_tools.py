"""Download the pinned release binaries in tools.lock.json into the shared cache.

Each archive is checked against its sha256 before it is unpacked; a mismatch stops
the script. Unpacking uses tarfile's "data" filter, which rejects absolute paths,
links that leave the target directory and device files. Nothing is executed.

Usage: python3 environment/fetch_tools.py [--record results/preflight/fetch-tools.json]
"""
import hashlib
import json
import os
import sys
import tarfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def main(argv):
    with open(os.path.join(HERE, "tools.lock.json")) as f:
        lock = json.load(f)
    cache = os.path.normpath(os.path.join(HERE, lock["cache_dir"]))
    os.makedirs(cache, exist_ok=True)
    pkg = os.path.dirname(HERE)
    record = {"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "cache": os.path.relpath(cache, pkg), "items": []}
    for item in lock["binaries"]:
        archive = os.path.join(cache, item["file"])
        downloaded = False
        if not os.path.exists(archive):
            tmp = archive + ".part"
            urllib.request.urlretrieve(item["url"], tmp)
            os.replace(tmp, archive)
            downloaded = True
        digest = sha256(archive)
        if digest != item["sha256"]:
            sys.exit(f"{item['file']}: sha256 {digest} does not match the pinned {item['sha256']}")
        target = os.path.join(cache, item["unpacks_to"])
        if not os.path.isdir(target):
            with tarfile.open(archive) as tar:
                tar.extractall(cache, filter="data")
        exe = os.path.join(cache, item["executable"])
        if not os.path.isfile(exe):
            sys.exit(f"{item['name']}: {exe} missing after unpacking")
        record["items"].append({"name": item["name"], "version": item["version"], "archive_sha256": digest,
                                "downloaded_now": downloaded, "executable": os.path.relpath(exe, pkg),
                                "executable_sha256": sha256(exe)})
        print(f"{item['name']} {item['version']}: ok ({os.path.relpath(exe, pkg)})")
    if "--record" in argv:
        out = argv[argv.index("--record") + 1]
        with open(out, "x") as f:
            json.dump(record, f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main(sys.argv[1:])

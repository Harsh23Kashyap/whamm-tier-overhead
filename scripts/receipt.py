"""Run one command and keep a gzip receipt of it (same fields as the toolkit's run_with_receipt).

The receipt holds the command, working directory, return code, timeout flag, wall
seconds, stdout, stderr and the sha256 of each declared input. It is written in
exclusive mode, so an existing receipt is never replaced.

Usage: python3 scripts/receipt.py <receipt.json.gz> [--cwd DIR] [--timeout S] [--input PATH ...] -- <command ...>
"""
import gzip
import hashlib
import json
import os
import subprocess
import sys
import time


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def run_with_receipt(cmd, receipt_path, cwd=None, timeout=3600, env=None, inputs=()):
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out, rc = True, None
        out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
    receipt = {
        "cmd": cmd, "cwd": cwd, "returncode": rc, "timed_out": timed_out,
        "seconds": round(time.time() - started, 3), "stdout": out, "stderr": err,
        "input_sha256": {p: sha256_file(p) for p in inputs},
    }
    os.makedirs(os.path.dirname(os.path.abspath(receipt_path)), exist_ok=True)
    with open(receipt_path, "xb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(json.dumps(receipt).encode())
    return receipt


def main(argv):
    if "--" not in argv or not argv:
        sys.exit(__doc__)
    split = argv.index("--")
    opts, cmd = argv[:split], argv[split + 1:]
    receipt_path, cwd, timeout, inputs = opts[0], None, 3600, []
    i = 1
    while i < len(opts):
        if opts[i] == "--cwd":
            cwd = opts[i + 1]; i += 2
        elif opts[i] == "--timeout":
            timeout = float(opts[i + 1]); i += 2
        elif opts[i] == "--input":
            inputs.append(opts[i + 1]); i += 2
        else:
            sys.exit(f"unknown option {opts[i]}")
    rec = run_with_receipt(cmd, receipt_path, cwd=cwd, timeout=timeout, inputs=inputs)
    print(f"returncode={rec['returncode']} timed_out={rec['timed_out']} seconds={rec['seconds']}")
    sys.stdout.write(rec["stdout"][-3000:])
    sys.stderr.write(rec["stderr"][-3000:])
    return 0 if rec["returncode"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

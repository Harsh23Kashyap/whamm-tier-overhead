"""Footnote-9 control modules: Whamm's per-site probes rewritten into the minimal form.

Whamm reaches a per-site record through a local (`i32.const B`, `local.set L`, then
`local.get L` before each access). The control keeps the record address B, the memarg and
every site, and drops the local round trip:

  counter  i32.const B, local.set L, local.get L, local.get L, i32.load M <memarg>,
           i32.const 1, i32.add, i32.store M <memarg>
     to    i32.const B, i32.const B, i32.load M <memarg>, i32.const 1, i32.add, i32.store M <memarg>
  flag     i32.const B, local.set L, local.get L, i32.const 1, i32.store M <memarg>
     to    i32.const B, i32.const 1, i32.store M <memarg>

Modes: min (the rewrite above); dense (min, and each counter moves from B to B/8, so the
counters sit in 4-byte slots in record order; counters only); none (no rewrite). With
--export-memories every memory without an export gets one (mem1, mem2, ...) for the memory
check. Without it the output keeps every section of the input except the code section,
and mode none must give back the input byte for byte. Outputs must validate under the
pinned wasm-tools and are never overwritten.

Usage: python3 scripts/minprobe.py one --mode min|dense|none --in IN.wasm --out OUT.wasm [--export-memories]
       python3 scripts/minprobe.py batch --cohort dev|eval --log LOG.json
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import protocol_common as pc  # noqa: E402

CONST = re.compile(r"i32\.const (-?\d+)$")
SET = re.compile(r"local\.set (\d+)$")
GET = re.compile(r"local\.get (\d+)$")
LOAD = re.compile(r"i32\.load (\d+)((?: offset=\d+)?(?: align=\d+)?)$")
STORE = re.compile(r"i32\.store (\d+)((?: offset=\d+)?(?: align=\d+)?)$")
ACCESS = re.compile(r"^(?:(?:[if](?:32|64)|v128)\.(?:load|store)\S*|memory\.\w+) (\d+)(?:\s|$)")
LOCAL_USE = re.compile(r"^local\.(?:get|set|tee) (\d+)$")
FUNC_START = re.compile(r"^  \(func\b")
MEMORY_DECL = re.compile(r"^  \(memory \(;(\d+);\)")
MEMORY_EXPORT = re.compile(r'^  \(export "([^"]*)" \(memory (\d+)\)\)')
EXPORT_LINE = re.compile(r'^  \(export "([^"]*)"')
CODE_SECTION = 10
CUSTOM_SECTION = 0


class RewriteError(Exception):
    pass


def match_counter(s, i):
    if i + 8 > len(s):
        return None
    c, st, g1, g2, ld, one, add, sto = s[i:i + 8]
    mc, ms, ml, mst = CONST.match(c), SET.match(st), LOAD.match(ld), STORE.match(sto)
    if not (mc and ms and ml and mst) or one != "i32.const 1" or add != "i32.add":
        return None
    local = ms.group(1)
    if g1 != f"local.get {local}" or g2 != f"local.get {local}":
        return None
    if ml.groups() != mst.groups():
        return None
    return int(mc.group(1)), int(local), int(ml.group(1)), ld, sto


def match_flag(s, i):
    if i + 5 > len(s):
        return None
    c, st, g1, one, sto = s[i:i + 5]
    mc, ms, mst = CONST.match(c), SET.match(st), STORE.match(sto)
    if not (mc and ms and mst) or one != "i32.const 1" or g1 != f"local.get {ms.group(1)}":
        return None
    return int(mc.group(1)), int(ms.group(1)), int(mst.group(1)), sto


def rewrite_body(body, mode, stats):
    s = [ln.strip() for ln in body]
    out, probe_locals, unmatched = [], set(), []
    i = 0
    while i < len(s):
        ind = body[i][: len(body[i]) - len(body[i].lstrip())]
        counter = match_counter(s, i) if mode != "none" else None
        flag = match_flag(s, i) if mode != "none" and not counter else None
        if counter:
            base, local, mem, ld, sto = counter
            if mode == "dense":
                if base % 32:
                    raise RewriteError(f"dense mode needs 32-byte records; got base {base}")
                base //= 8
            out += [f"{ind}i32.const {base}", f"{ind}i32.const {base}", f"{ind}{ld}", f"{ind}i32.const 1",
                    f"{ind}i32.add", f"{ind}{sto}"]
            probe_locals.add(local)
            stats["memories"].add(mem)
            stats["counters"] += 1
            i += 8
        elif flag:
            if mode == "dense":
                raise RewriteError("dense mode is for counters; found a flag store")
            base, local, mem, sto = flag
            out += [f"{ind}i32.const {base}", f"{ind}i32.const 1", f"{ind}{sto}"]
            probe_locals.add(local)
            stats["memories"].add(mem)
            stats["flags"] += 1
            i += 5
        else:
            m = ACCESS.match(s[i])
            if m:
                unmatched.append(int(m.group(1)))
            out.append(body[i])
            i += 1
    for ln in out:
        m = LOCAL_USE.match(ln.strip())
        if m and int(m.group(1)) in probe_locals:
            raise RewriteError(f"probe local {m.group(1)} is used outside a probe sequence")
    return out, unmatched


def rewrite_text(wat, mode, export_memories=False):
    lines = wat.split("\n")
    stats = {"counters": 0, "flags": 0, "memories": set()}
    out, unmatched = [], []
    i = 0
    while i < len(lines):
        out.append(lines[i])
        if FUNC_START.match(lines[i]) and lines[i].count("(") > lines[i].count(")"):
            j = i + 1
            while j < len(lines) and lines[j] != "  )":
                j += 1
            if j == len(lines):
                raise RewriteError("unterminated function")
            body, miss = rewrite_body(lines[i + 1:j], mode, stats)
            out += body
            unmatched += miss
            i = j
            continue
        i += 1
    if len(stats["memories"]) > 1:
        raise RewriteError(f"probes use more than one memory: {sorted(stats['memories'])}")
    probe_mem = next(iter(stats["memories"]), None)
    if export_memories:
        out = add_memory_exports(out)
    return "\n".join(out), {
        "counters": stats["counters"], "flags": stats["flags"], "probe_memory": probe_mem,
        "unmatched_probe_accesses": sum(1 for m in unmatched if m == probe_mem) if probe_mem is not None else 0,
    }


def add_memory_exports(lines):
    declared = [int(m.group(1)) for ln in lines if (m := MEMORY_DECL.match(ln))]
    exported = {int(m.group(2)) for ln in lines if (m := MEMORY_EXPORT.match(ln))}
    names = {m.group(1) for ln in lines if (m := EXPORT_LINE.match(ln))}
    new = []
    for idx in declared:
        if idx not in exported:
            name = f"mem{idx}"
            if name in names:
                raise RewriteError(f"export name {name} already taken")
            new.append(f'  (export "{name}" (memory {idx}))')
    anchor = max((n for n, ln in enumerate(lines) if EXPORT_LINE.match(ln) or MEMORY_DECL.match(ln)), default=None)
    if anchor is None:
        raise RewriteError("module declares no memory")
    return lines[:anchor + 1] + new + lines[anchor + 1:]


def uleb(data, i):
    value, shift = 0, 0
    while True:
        byte = data[i]
        value |= (byte & 0x7F) << shift
        i += 1
        if byte < 0x80:
            return value, i
        shift += 7


def sections(data):
    if data[:8] != b"\0asm\x01\0\0\0":
        raise RewriteError("not a core wasm module")
    out, i = [], 8
    while i < len(data):
        size, body = uleb(data, i + 1)
        out.append((data[i], data[i:body + size]))
        i = body + size
    return out


def splice_code(original, rebuilt):
    """The input's bytes with only its code section taken from the rebuilt module."""
    a, b = sections(original), sections(rebuilt)
    if [sid for sid, _ in a] != [sid for sid, _ in b]:
        raise RewriteError("the text round trip changed the section list")
    parts = []
    for (sid, raw_a), (_, raw_b) in zip(a, b):
        if sid == CODE_SECTION:
            parts.append(raw_b)
        elif sid == CUSTOM_SECTION or raw_a == raw_b:
            parts.append(raw_a)
        else:
            raise RewriteError(f"the text round trip changed section {sid}")
    return original[:8] + b"".join(parts)


def run_tool(args, **kw):
    proc = subprocess.run([os.path.join(pc.PKG, pc.WASM_TOOLS), *args], capture_output=True, **kw)
    if proc.returncode != 0:
        err = proc.stderr if isinstance(proc.stderr, str) else proc.stderr.decode(errors="replace")
        raise RewriteError(f"wasm-tools {args[0]} failed: {err[-400:]}")
    return proc.stdout


def rewrite_module(data, mode, export_memories=False):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.wasm")
        with open(src, "wb") as f:
            f.write(data)
        wat = run_tool(["print", src], text=True)
        text, info = rewrite_text(wat, mode, export_memories)
        wat_path, rebuilt_path = os.path.join(tmp, "out.wat"), os.path.join(tmp, "out.wasm")
        with open(wat_path, "w") as f:
            f.write(text)
        run_tool(["parse", wat_path, "-o", rebuilt_path])
        with open(rebuilt_path, "rb") as f:
            rebuilt = f.read()
        out = rebuilt if export_memories else splice_code(data, rebuilt)
        check = os.path.join(tmp, "check.wasm")
        with open(check, "wb") as f:
            f.write(out)
        run_tool(["validate", check])
    return out, info


def write_new(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "xb") as f:
        f.write(data)


def one(argv):
    p = argparse.ArgumentParser(prog="minprobe.py one")
    p.add_argument("--mode", required=True, choices=["min", "dense", "none"])
    p.add_argument("--in", dest="src", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--export-memories", action="store_true")
    a = p.parse_args(argv)
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists; outputs are never overwritten")
    with open(a.src, "rb") as f:
        data = f.read()
    out, info = rewrite_module(data, a.mode, a.export_memories)
    write_new(a.out, out)
    print(json.dumps({**info, "output": a.out, "sha256": pc.sha256(a.out)}))
    return 0


def jobs(program):
    for mon in pc.PER_SITE:
        for kind in ("noreport", "report"):
            yield mon, "min", False, f"{mon}-{kind}", f"{mon}-min-{kind}"
        yield mon, "none", True, f"{mon}-noreport", f"{mon}-x-noreport"
        yield mon, "min", True, f"{mon}-noreport", f"{mon}-min-x-noreport"
    yield "hotness", "dense", False, "hotness-noreport", "hotness-dense-noreport"
    yield "hotness", "dense", True, "hotness-noreport", "hotness-dense-x-noreport"


def batch(argv):
    p = argparse.ArgumentParser(prog="minprobe.py batch")
    p.add_argument("--cohort", required=True, choices=["dev", "eval"])
    p.add_argument("--log", required=True)
    a = p.parse_args(argv)
    name, log_path = a.cohort, os.path.relpath(os.path.abspath(a.log), pc.PKG)
    os.chdir(pc.PKG)
    if os.path.exists(log_path):
        sys.exit(f"{log_path} exists; outputs are never overwritten")
    if name == "eval":
        problems = pc.seal_problems() + pc.input_problems()
        if problems:
            sys.exit("refusing to build evaluation-cohort controls: " + "; ".join(problems))
    programs = pc.cohort(name, pc.sorted_programs())
    records, checks = [], []
    for program in programs:
        counts = {}
        for mon, mode, export, src_variant, dst_variant in jobs(program):
            src, dst = pc.module_path(program, src_variant), pc.module_path(program, dst_variant)
            rec = {"program": program, "monitor": mon, "mode": mode, "export_memories": export,
                   "input": src, "output": dst, "returncode": 1}
            t0 = time.time()
            try:
                if os.path.exists(dst):
                    raise RewriteError(f"{dst} exists; outputs are never overwritten")
                with open(src, "rb") as f:
                    data = f.read()
                rec["input_sha256"] = pc.sha256(src)
                out, info = rewrite_module(data, mode, export)
                write_new(dst, out)
                rec.update(info, sha256=pc.sha256(dst), bytes=len(out), returncode=0)
                counts[(mon, dst_variant.rsplit("-", 1)[1], mode, export)] = (info["counters"], info["flags"])
            except (RewriteError, OSError) as exc:
                rec["error"] = str(exc)[:400]
            rec["seconds"] = round(time.time() - t0, 3)
            records.append(rec)
            print(f"{program:15s} {dst_variant:28s} rc={rec['returncode']} counters={rec.get('counters', '-')} "
                  f"flags={rec.get('flags', '-')} unmatched={rec.get('unmatched_probe_accesses', '-')}", flush=True)
        for mon in pc.PER_SITE:
            src = pc.module_path(program, f"{mon}-noreport")
            entry = {"program": program, "monitor": mon}
            try:
                with open(src, "rb") as f:
                    data = f.read()
                entry["roundtrip_identical"] = rewrite_module(data, "none")[0] == data
            except (RewriteError, OSError) as exc:
                entry["roundtrip_identical"], entry["error"] = False, str(exc)[:400]
            noreport, report = counts.get((mon, "noreport", "min", False)), counts.get((mon, "report", "min", False))
            entry["sites_noreport"], entry["sites_report"] = noreport, report
            entry["same_sites_in_both_modules"] = noreport is not None and noreport == report
            entry["ok"] = entry["roundtrip_identical"] and entry["same_sites_in_both_modules"]
            checks.append(entry)
    unmatched = [r for r in records if r["returncode"] == 0 and "noreport" in r["output"] and r["unmatched_probe_accesses"]]
    failed = [r for r in records if r["returncode"] != 0]
    log = {"cohort": name, "wasm_tools": pc.WASM_TOOLS, "wasm_tools_sha256": pc.sha256(pc.WASM_TOOLS),
           "minprobe_sha256": pc.sha256("scripts/minprobe.py"), "records": records, "checks": checks,
           "noreport_modules_with_unmatched_probe_accesses": [r["output"] for r in unmatched],
           "passed": not failed and not unmatched and all(c["ok"] for c in checks)}
    with open(log_path, "x") as f:
        json.dump(log, f, indent=1)
        f.write("\n")
    print(f"{len(records) - len(failed)} of {len(records)} control modules built; checks passed: {log['passed']}")
    return 0 if log["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("one", "batch"):
        sys.exit(__doc__)
    sys.exit(one(sys.argv[2:]) if sys.argv[1] == "one" else batch(sys.argv[2:]))

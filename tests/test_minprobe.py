"""scripts/minprobe.py and the memory tools on synthetic modules in tests/fixtures."""
import gzip
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "scripts"))
import eval_analyze  # noqa: E402
import minprobe  # noqa: E402
import protocol_common as pc  # noqa: E402

WASM_TOOLS = os.path.join(PKG, pc.WASM_TOOLS)
try:
    import wasmtime  # noqa: F401
    HAVE_WASMTIME = True
except ImportError:
    HAVE_WASMTIME = False


def assemble(name):
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "m.wasm")
        subprocess.run([WASM_TOOLS, "parse", os.path.join(HERE, "fixtures", name), "-o", out], check=True)
        with open(out, "rb") as f:
            return f.read()


def printed(name):
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "m.wasm")
        with open(path, "wb") as f:
            f.write(assemble(name))
        return subprocess.run([WASM_TOOLS, "print", path], check=True, capture_output=True, text=True).stdout


def contains_run(lines, run):
    return any(lines[i:i + len(run)] == run for i in range(len(lines)))


@unittest.skipUnless(os.path.exists(WASM_TOOLS), "pinned wasm-tools not present")
class RewriteText(unittest.TestCase):
    def test_counter_and_flag_lose_the_local_and_the_decoy_stays(self):
        text, info = minprobe.rewrite_text(printed("probe_ok.wat"), "min")
        self.assertEqual(info, {"counters": 1, "flags": 1, "probe_memory": 2, "unmatched_probe_accesses": 2})
        lines = [ln.strip() for ln in text.split("\n")]
        self.assertTrue(contains_run(lines, ["i32.const 32", "i32.const 32", "i32.load 2 offset=28 align=1",
                                             "i32.const 1", "i32.add", "i32.store 2 offset=28 align=1"]))
        self.assertTrue(contains_run(lines, ["i32.const 64", "i32.const 1", "i32.store 2 offset=28 align=1"]))
        self.assertNotIn("local.set 1", lines)
        self.assertIn("local.set 2", lines)
        self.assertIn("i32.const 2", lines)

    def test_probe_local_read_elsewhere_is_refused(self):
        with self.assertRaises(minprobe.RewriteError):
            minprobe.rewrite_text(printed("probe_shared_local.wat"), "min")

    def test_dense_refuses_flag_stores(self):
        with self.assertRaises(minprobe.RewriteError):
            minprobe.rewrite_text(printed("probe_ok.wat"), "dense")

    def test_dense_moves_counters_to_four_byte_slots(self):
        text, info = minprobe.rewrite_text(printed("probe_counters.wat"), "dense")
        self.assertEqual(info["counters"], 3)
        lines = [ln.strip() for ln in text.split("\n")]
        for base in (0, 4, 8):
            self.assertTrue(contains_run(lines, [f"i32.const {base}", f"i32.const {base}", "i32.load 1 offset=28 align=1"]))
        self.assertFalse(contains_run(lines, ["i32.const 64", "i32.const 64"]))

    def test_none_mode_changes_nothing(self):
        wat = printed("probe_ok.wat")
        self.assertEqual(minprobe.rewrite_text(wat, "none")[0], wat)


@unittest.skipUnless(os.path.exists(WASM_TOOLS), "pinned wasm-tools not present")
class RewriteModule(unittest.TestCase):
    def test_round_trip_without_rewrite_is_byte_identical(self):
        data = assemble("probe_ok.wat")
        self.assertEqual(minprobe.rewrite_module(data, "none")[0], data)

    def test_only_the_code_section_changes(self):
        data = assemble("probe_ok.wat")
        out, _ = minprobe.rewrite_module(data, "min")
        a, b = minprobe.sections(data), minprobe.sections(out)
        self.assertEqual([s for s, _ in a], [s for s, _ in b])
        for (sid, raw_a), (_, raw_b) in zip(a, b):
            if sid != minprobe.CODE_SECTION:
                self.assertEqual(raw_a, raw_b)
        self.assertNotEqual(data, out)

    def test_export_memories_adds_one_export_per_unexported_memory(self):
        out, _ = minprobe.rewrite_module(assemble("probe_ok.wat"), "min", export_memories=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "m.wasm")
            with open(path, "wb") as f:
                f.write(out)
            text = subprocess.run([WASM_TOOLS, "print", path], check=True, capture_output=True, text=True).stdout
        self.assertIn('(export "mem1" (memory 1))', text)
        self.assertIn('(export "mem2" (memory 2))', text)
        self.assertIn('(export "memory" (memory 0))', text)

    def test_existing_output_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = os.path.join(tmp, "in.wasm"), os.path.join(tmp, "out.wasm")
            for path in (src, dst):
                with open(path, "wb") as f:
                    f.write(assemble("probe_ok.wat"))
            with self.assertRaises(SystemExit):
                minprobe.one(["--mode", "min", "--in", src, "--out", dst])


@unittest.skipUnless(HAVE_WASMTIME and os.path.exists(WASM_TOOLS), "needs the wasmtime package and wasm-tools")
class MemoryCheck(unittest.TestCase):
    def run_memory(self, tmp, name, data):
        app = os.path.join(tmp, f"{name}.wasm")
        with open(app, "wb") as f:
            f.write(data)
        out, dump = os.path.join(tmp, f"{name}.json"), os.path.join(tmp, name)
        subprocess.run([sys.executable, os.path.join(PKG, "scripts/wt_memory.py"), "--tier", "winch", "--app", app,
                        "--out", out, "--dump", dump], check=True)
        with open(out) as f:
            return json.load(f), dump

    def test_min_control_leaves_every_memory_identical(self):
        data = assemble("probe_ok.wat")
        with tempfile.TemporaryDirectory() as tmp:
            whamm, _ = self.run_memory(tmp, "whamm", minprobe.rewrite_module(data, "none", True)[0])
            control, _ = self.run_memory(tmp, "control", minprobe.rewrite_module(data, "min", True)[0])
        self.assertEqual(whamm["exit_codes"], [0])
        self.assertEqual(set(whamm["memories"]), {"memory", "mem1", "mem2"})
        self.assertEqual(whamm["memories"], control["memories"])

    def test_dense_control_keeps_the_counts(self):
        data = assemble("probe_counters.wat")
        with tempfile.TemporaryDirectory() as tmp:
            _, dump_w = self.run_memory(tmp, "whamm", minprobe.rewrite_module(data, "none", True)[0])
            _, dump_d = self.run_memory(tmp, "dense", minprobe.rewrite_module(data, "dense", True)[0])
            with gzip.open(os.path.join(dump_w, "mem1.bin.gz")) as a, gzip.open(os.path.join(dump_d, "mem1.bin.gz")) as b:
                w, d = a.read(), b.read()
        self.assertEqual([struct.unpack_from("<I", w, 28 + 32 * i)[0] for i in range(3)], [7, 7, 4])
        self.assertTrue(eval_analyze.dense_counters_match(w, d))
        self.assertFalse(eval_analyze.dense_counters_match(w, w))


@unittest.skipUnless(os.path.exists(pc.NODE) and os.path.exists(WASM_TOOLS), "needs the pinned node")
class V8MemoryCheck(unittest.TestCase):
    def test_min_control_matches_on_liftoff_and_turbofan(self):
        data = assemble("probe_ok.wat")
        results = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name, mode in (("whamm", "none"), ("control", "min")):
                app = os.path.join(tmp, f"{name}.wasm")
                with open(app, "wb") as f:
                    f.write(minprobe.rewrite_module(data, mode, True)[0])
                for tier, flag in (("liftoff", "--liftoff-only"), ("turbofan", "--no-liftoff")):
                    out = os.path.join(tmp, f"{name}-{tier}.json")
                    subprocess.run([pc.NODE, "--no-warnings", "--no-wasm-lazy-compilation", flag,
                                    os.path.join(PKG, "scripts/v8_memory.mjs"), "--tier", tier, "--app", app,
                                    "--out", out], check=True)
                    with open(out) as f:
                        results[(name, tier)] = json.load(f)["memories"]
        for tier in ("liftoff", "turbofan"):
            self.assertEqual(results[("whamm", tier)], results[("control", tier)])
        self.assertEqual(results[("whamm", "liftoff")], results[("whamm", "turbofan")])


if __name__ == "__main__":
    unittest.main()

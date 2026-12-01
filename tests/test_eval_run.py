"""scripts/eval_run.py and scripts/protocol_common.py: cohort rule, cell order, seal and overwrite refusals."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "scripts"))
import eval_run  # noqa: E402
import protocol_common as pc  # noqa: E402

NAMES = [f"p{i:02d}" for i in range(1, 30)]


class InTempPackage(unittest.TestCase):
    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        self.pkg = self.tmp.name

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.pkg, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def seal(self, files):
        self.write(pc.SEAL, json.dumps({"label": "protocol", "files": {f: pc.sha256(os.path.join(self.pkg, f)) for f in files}}))


class Cohort(unittest.TestCase):
    def test_positions_rule(self):
        self.assertEqual(pc.cohort("dev", NAMES), ["p03", "p09", "p15", "p21", "p27"])
        evaluation = pc.cohort("eval", NAMES)
        self.assertEqual(len(evaluation), 24)
        self.assertFalse(set(evaluation) & set(pc.cohort("dev", NAMES)))
        self.assertEqual(evaluation[:3], ["p01", "p02", "p04"])

    def test_wrong_program_count_is_refused(self):
        with self.assertRaises(ValueError):
            pc.cohort("eval", NAMES[:28])
        with self.assertRaises(ValueError):
            pc.cohort("eval", NAMES[:28] + ["p01"])

    @unittest.skipUnless(os.path.exists(os.path.join(PKG, pc.SORTED)), "artifact clone not present")
    def test_real_sorted_list(self):
        order = pc.sorted_programs()
        self.assertEqual(pc.cohort("dev", order), ["gesummv", "trmm", "syr2k", "adi", "lu"])
        evaluation = pc.cohort("eval", order)
        self.assertEqual((len(evaluation), evaluation[0], evaluation[-1]), (24, "jacobi-1d", "floyd-warshall"))


class Plans(unittest.TestCase):
    def test_variants_per_kind(self):
        self.assertTrue(all(v.endswith("-report") for v in pc.plan_variants("correct")))
        self.assertTrue(all(v.endswith("-noreport") for v in pc.plan_variants("memory")))
        timed = pc.plan_variants("time")
        self.assertEqual(len(timed), 13)
        self.assertFalse([v for v in timed if "-x-" in v])
        self.assertEqual(set(pc.plan_variants("memory")) - set(timed), {f"{k}-noreport" for k in pc.CHECK_EXPORTS})

    def test_timing_cell_order(self):
        order = eval_run.cells(["a", "b"], "time")
        self.assertEqual(order, eval_run.cells(["a", "b"], "time"))
        self.assertEqual(len(order), 2 * 16 * 4)
        self.assertEqual(len(set(order)), len(order))
        for program in ("a", "b"):
            variants = [v for p, v, _ in order if p == program][::4]
            self.assertEqual((variants[0], variants[7], variants[-1]), ("base", "base-mid", "base-post"))
        self.assertEqual([t for _, _, t in order[4:8]], ["cranelift", "liftoff", "turbofan", "winch"])

    def test_module_paths_and_libraries(self):
        self.assertEqual(pc.module_path("lu", "hotness-noreport"), "private/out/whamm/hotness/lu-noreport.wasm")
        self.assertEqual(pc.module_path("lu", "hotness-min-x-noreport"), "private/out/control/hotness-min-x/lu-noreport.wasm")
        self.assertEqual(pc.module_path("lu", "base-mid"), f"{pc.SUITE}/lu.wasm")
        self.assertEqual([n for n, _ in pc.libraries("cache-sim-noreport")], ["whamm_core", "cache"])
        self.assertEqual(pc.libraries("base"), [])

    def test_cell_commands(self):
        cmd = eval_run.cell_command("time", "turbofan", "a.wasm", [("whamm_core", "c.wasm")], "o.json")
        self.assertIn("--no-liftoff", cmd)
        self.assertIn("--expose-gc", cmd)
        self.assertEqual(cmd[cmd.index("--warmup") + 1:cmd.index("--warmup") + 4], ["3", "--runs", "7"])
        cmd = eval_run.cell_command("memory", "winch", "a.wasm", [], "o.json", "s.txt", "dump")
        self.assertIn("scripts/wt_memory.py", cmd)
        self.assertEqual(cmd[-4:], ["--stdout", "s.txt", "--dump", "dump"])


class Spread(InTempPackage):
    def test_retry_decision(self):
        steady = [100, 101, 99, 100, 102, 100, 98]
        noisy = [100, 120, 80, 100, 130, 70, 100]
        self.assertLess(pc.robust_spread(steady), pc.SPREAD_LIMIT)
        self.assertGreater(pc.robust_spread(noisy), pc.SPREAD_LIMIT)
        for name, runs, expect in (("a.json", steady, False), ("b.json", noisy, True)):
            self.write(name, json.dumps({"run_ns": runs}))
            self.assertEqual(eval_run.needs_retry("time", os.path.join(self.pkg, name))[0], expect)
        self.assertFalse(eval_run.needs_retry("memory", os.path.join(self.pkg, "b.json"))[0])


class Seal(InTempPackage):
    def test_missing_seal(self):
        self.assertEqual(pc.seal_problems(self.pkg), [f"no seal at {pc.SEAL}"])

    def test_seal_must_cover_the_protocol(self):
        self.write("a.py", "x = 1\n")
        self.seal(["a.py"])
        self.assertEqual(pc.seal_problems(self.pkg), ["the seal does not cover PROTOCOL.md"])

    def test_intact_and_changed_files(self):
        self.write("PROTOCOL.md", "# Protocol\n")
        self.write("a.py", "x = 1\n")
        self.seal(["PROTOCOL.md", "a.py"])
        self.assertEqual(pc.seal_problems(self.pkg), [])
        self.write("a.py", "x = 2\n")
        self.assertEqual(pc.seal_problems(self.pkg), ["changed: a.py"])
        os.remove(os.path.join(self.pkg, "a.py"))
        self.assertEqual(pc.seal_problems(self.pkg), ["missing: a.py"])

    def test_toolkit_and_local_checks_agree(self):
        self.write("PROTOCOL.md", "# Protocol\n")
        self.seal(["PROTOCOL.md"])
        self.write("PROTOCOL.md", "# Changed\n")
        self.assertEqual(pc.CHECK_SEAL(self.pkg), pc._check_seal_local(self.pkg))

    @unittest.skipUnless(os.path.isdir(os.path.join(pc.TOOLKIT, "prt")), "toolkit not present")
    def test_toolkit_check_is_used_when_present(self):
        self.assertIsNot(pc.CHECK_SEAL, pc._check_seal_local)


class Refusals(InTempPackage):
    def test_evaluation_plan_needs_a_seal(self):
        with self.assertRaises(SystemExit) as ctx:
            eval_run.main(["eval-time", os.path.join(self.pkg, "results/run1")], pkg=self.pkg)
        self.assertIn("refusing to start eval-time", str(ctx.exception.code))
        self.assertIn("no seal", str(ctx.exception.code))
        self.assertFalse(os.path.exists(os.path.join(self.pkg, "results/run1")))

    def test_existing_run_directory_is_refused(self):
        self.write("results/run1/plan.json", "{}")
        with self.assertRaises(SystemExit) as ctx:
            eval_run.main(["dev-time", os.path.join(self.pkg, "results/run1")], pkg=self.pkg)
        self.assertIn("exists", str(ctx.exception.code))

    def test_run_directory_outside_the_package_is_refused(self):
        with self.assertRaises(SystemExit) as ctx:
            eval_run.main(["dev-time", os.path.join(self.pkg, "..", "elsewhere")], pkg=self.pkg)
        self.assertIn("inside the package", str(ctx.exception.code))

    def test_changed_input_is_refused(self):
        self.write("PROTOCOL.md", "# Protocol\n")
        self.seal(["PROTOCOL.md"])
        self.write("in.bin", "a")
        self.write(pc.INPUTS_LOCK, json.dumps({"files": {"in.bin": pc.sha256(os.path.join(self.pkg, "in.bin"))}}))
        self.assertEqual(eval_run.preconditions("eval", self.pkg), [])
        self.write("in.bin", "b")
        self.assertEqual(eval_run.preconditions("eval", self.pkg), ["changed: in.bin"])

    def test_module_not_matching_its_build_log_is_reported(self):
        self.write("private/out/whamm/icount/p03-noreport.wasm", "module")
        self.write("results/preflight/instrument-dev.json", json.dumps({"records": [
            {"returncode": 0, "output": "private/out/whamm/icount/p03-noreport.wasm", "sha256": "0" * 64}]}))
        missing, problems, _ = eval_run.module_status([("p03", "icount-noreport", "winch"), ("p03", "imix-noreport", "winch")],
                                                      "dev", self.pkg)
        self.assertEqual(missing, {"private/out/whamm/imix/p03-noreport.wasm"})
        self.assertEqual(problems, ["private/out/whamm/icount/p03-noreport.wasm does not match its build log"])


if __name__ == "__main__":
    unittest.main()

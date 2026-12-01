"""scripts/eval_analyze.py on synthetic runs with known answers."""
import gzip
import json
import math
import os
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "scripts"))
import eval_analyze as ea  # noqa: E402
import protocol_common as pc  # noqa: E402

TU = {"winch": 1e6, "cranelift": 5e5, "liftoff": 1e6, "turbofan": 5e5}


def cell(runs, exit_codes=(0,)):
    return {"first": {"exit_codes": list(exit_codes), "errors": [], "run_ns": list(runs), "app_compile_ns": 1000},
            "retry": None}


def scenario(ks, monitor="icount", ro_base=5.0, outlier=None):
    """Cells in which program p has k = ks[p] for one monitor in both engines."""
    cells = {}
    for p, k in ks.items():
        for t in pc.TIERS:
            for b in pc.BASES:
                cells[(t, p, b)] = cell([TU[t]] * 7)
        for b, o in pc.ENGINES.values():
            cells[(b, p, f"{monitor}-noreport")] = cell([TU[b] * ro_base] * 7)
            runs = [TU[o] * (1 + k * (ro_base - 1))] * 7
            if outlier:
                runs[-1] *= outlier
            cells[(o, p, f"{monitor}-noreport")] = cell(runs)
    return cells


def analyse(ks, **kw):
    tm = ea.Timing(scenario(ks, **kw), list(ks))
    cells = ea.primary_cells(tm, lambda p, m: True)
    return cells, ea.label_cells(cells)


def programs(n):
    return [f"q{i:02d}" for i in range(n)]


class Distributions(unittest.TestCase):
    def test_t_quantiles_match_tables(self):
        self.assertAlmostEqual(ea.t_ppf(0.975, 23), 2.0687, places=3)
        self.assertAlmostEqual(ea.t_ppf(0.975, 10), 2.2281, places=3)
        self.assertAlmostEqual(ea.t_ppf(0.95, 23), 1.7139, places=3)
        self.assertAlmostEqual(ea.t_ppf(0.995, 23), 2.8073, places=3)
        self.assertAlmostEqual(ea.t_ppf(0.80, 23), 0.858, places=2)
        self.assertAlmostEqual(ea.t_cdf(0.0, 5), 0.5, places=12)
        self.assertAlmostEqual(ea.t_cdf(2.0, 100000), 0.97725, places=4)

    def test_sign_test(self):
        self.assertAlmostEqual(ea.sign_test(0, 10), 2 / 1024)
        self.assertAlmostEqual(ea.sign_test(2, 8), 2 * (1 + 10 + 45) / 1024)
        self.assertEqual(ea.sign_test(5, 5), 1.0)
        self.assertEqual(ea.sign_test(0, 0), 1.0)

    def test_holm(self):
        adj = ea.holm([0.01, 0.04, 0.03, 0.2])
        for got, want in zip(adj, [0.04, 0.09, 0.09, 0.2]):
            self.assertAlmostEqual(got, want)
        self.assertEqual(ea.holm([None, 0.02]), [None, 0.02])

    def test_bootstrap_is_seeded_and_sided(self):
        xs = [0.1, 0.2, 0.15, 0.3, 0.25, 0.12, 0.18]
        self.assertEqual(ea.bootstrap(xs, "a"), ea.bootstrap(xs, "a"))
        self.assertNotEqual(ea.bootstrap(xs, "a")["ci95_log"], ea.bootstrap(xs, "b")["ci95_log"])
        res = ea.bootstrap(xs, "a")
        self.assertLess(res["ci95_log"][0], sum(xs) / len(xs))
        self.assertLess(res["p_dir"], 0.001)
        self.assertGreater(res["p_eq"], 0.05)
        tight = ea.bootstrap([0.01, -0.01, 0.02, -0.02, 0.0, 0.01], "c")
        self.assertLess(tight["p_eq"], 0.001)


class CellChoice(unittest.TestCase):
    steady = [100, 101, 99, 100, 102, 100, 98]
    noisy = [100, 120, 80, 100, 130, 70, 100]

    def rec(self, runs, codes=(0,)):
        return {"exit_codes": list(codes), "errors": [], "run_ns": runs}

    def test_rules(self):
        self.assertEqual(ea.choose_runs(self.rec(self.steady), None)[1], "ok")
        self.assertEqual(ea.choose_runs(self.rec(self.noisy), self.rec(self.steady))[1], "retry")
        self.assertEqual(ea.choose_runs(self.rec(self.noisy), self.rec(self.noisy)), (None, "noisy"))
        self.assertEqual(ea.choose_runs(self.rec(self.steady, (1,)), None), (None, "failed"))
        self.assertEqual(ea.choose_runs(self.rec(self.steady[:6]), None), (None, "noisy"))
        self.assertEqual(ea.choose_runs(None, None), (None, "missing"))


class Labels(unittest.TestCase):
    def test_lower(self):
        cells, labels = analyse({p: 0.5 for p in programs(20)})
        self.assertAlmostEqual(cells["wasmtime/icount"]["K"], 0.5)
        self.assertEqual(cells["v8/icount"]["discordant_lower"], 20)
        self.assertEqual(labels["wasmtime/icount"]["label"], "lower")
        self.assertTrue(labels["v8/icount"]["beyond_margin"])
        self.assertEqual(labels["wasmtime/imix"]["label"], "inconclusive")

    def test_higher_and_tie(self):
        self.assertEqual(analyse({p: 2.0 for p in programs(20)})[1]["v8/icount"]["label"], "higher")
        self.assertEqual(analyse({p: 1.0 for p in programs(20)})[1]["v8/icount"]["label"], "tie")

    def test_too_few_programs(self):
        labels = analyse({p: 0.5 for p in programs(14)})[1]
        self.assertEqual(labels["wasmtime/icount"]["reason"], "fewer than 15 usable programs")

    def test_discordant_floor(self):
        cells, labels = analyse({p: 0.7 for p in programs(20)}, outlier=1.6)
        self.assertAlmostEqual(cells["wasmtime/icount"]["K"], 0.7)
        self.assertEqual(cells["wasmtime/icount"]["discordant_lower"], 0)
        self.assertEqual(labels["wasmtime/icount"]["reason"], "discordant-pair floor not met")

    def test_spread_without_direction(self):
        ks = {p: (0.5 if i % 2 else 2.0) for i, p in enumerate(programs(20))}
        self.assertEqual(analyse(ks)[1]["wasmtime/icount"]["label"], "inconclusive")

    def test_floor_on_baseline_overhead(self):
        tm = ea.Timing(scenario({p: 0.5 for p in programs(16)}, ro_base=1.2), programs(16))
        xs, excluded = ea.k_values(tm, "wasmtime", "icount", lambda p: True)
        self.assertEqual((len(xs), set(excluded.values())), (0, {"RO on winch below 1.25"}))

    def test_engine_reading(self):
        labels = {f"{e}/{m}": {"label": "lower"} for e in pc.ENGINES for m in pc.PRIMARY}
        labels["v8/hotness"]["label"] = labels["v8/instr-coverage"]["label"] = "higher"
        reading = ea.engine_reading(labels)
        self.assertEqual(reading["wasmtime"]["reading"], "code-quality account supported")
        self.assertEqual(reading["v8"]["reading"], "state-traffic account supported")

    def test_projection_formula(self):
        cells, _ = analyse({p: v for p, v in zip(programs(5), [0.4, 0.5, 0.6, 0.45, 0.55])})
        proj = ea.projections(cells)["wasmtime/icount"]
        sd = proj["sd_log_programs"]
        self.assertAlmostEqual(proj["half_width_log_24"], ea.t_ppf(0.975, 23) * sd / math.sqrt(24))
        self.assertIsNone(ea.projections(cells)["wasmtime/imix"])


class Dense(unittest.TestCase):
    def test_counter_vectors(self):
        whamm, dense = bytearray(64), bytearray(64)
        struct.pack_into("<I", whamm, 28, 5)
        struct.pack_into("<I", whamm, 60, 3)
        struct.pack_into("<I", dense, 28, 5)
        struct.pack_into("<I", dense, 32, 3)
        self.assertTrue(ea.dense_counters_match(bytes(whamm), bytes(dense)))
        struct.pack_into("<I", dense, 40, 1)
        self.assertFalse(ea.dense_counters_match(bytes(whamm), bytes(dense)))


class CorrectSummary(unittest.TestCase):
    def setUp(self):
        self.cwd = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def build(self, tamper=None):
        prog, n = "p03", 0
        for run, kind in (("cr", "correct"), ("mr", "memory")):
            os.makedirs(run)
            with open(f"{run}/plan.json", "w") as f:
                json.dump({"plan": f"dev-{kind}", "cohort": "dev", "kind": kind, "programs": [prog]}, f)

        def add(run, variant, tier, stdout_hash, size, memories=None):
            nonlocal n
            out = f"{run}/cells/{tier}/{prog}/{variant}.json"
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w") as f:
                json.dump({"exit_codes": [0], "errors": [], **({"memories": memories} if memories else {})}, f)
            with open(f"{run}/progress.jsonl", "a") as f:
                f.write(json.dumps({"n": n, "attempt": 0, "program": prog, "variant": variant, "tier": tier,
                                    "returncode": 0, "timed_out": False, "seconds": 0.1, "out": out,
                                    "stdout_sha256": stdout_hash, "stdout_bytes": size}) + "\n")
            n += 1

        app = {"memory": {"bytes": 8, "sha256": "M0"}}
        strings = {"bytes": 4, "sha256": "S"}
        whamm, dense = bytearray(64), bytearray(64)
        for buf, offsets in ((whamm, (28, 60)), (dense, (28, 32))):
            for off, value in zip(offsets, (5, 3)):
                struct.pack_into("<I", buf, off, value)
        for t in pc.TIERS:
            add("cr", "base", t, "E", 0)
            for m in pc.MONITORS:
                add("cr", f"{m}-report", t, f"R-{m}", 10)
            for m in pc.PER_SITE:
                add("cr", f"{m}-min-report", t, f"R-{m}", 10)
            add("mr", "base", t, "E", 0, app)
            for k in pc.MONITORS + pc.CONTROLS:
                add("mr", f"{k}-noreport", t, "E", 0, app)
            for m in pc.PER_SITE:
                add("mr", f"{m}-x-noreport", t, "E", 0, {**app, "mem1": strings, "mem2": {"bytes": 64, "sha256": f"P-{m}"}})
                probe = "TAMPERED" if tamper == (m, t) else f"P-{m}"
                add("mr", f"{m}-min-x-noreport", t, "E", 0, {**app, "mem1": strings, "mem2": {"bytes": 64, "sha256": probe}})
            add("mr", "hotness-dense-x-noreport", t, "E", 0, {**app, "mem1": strings, "mem2": {"bytes": 64, "sha256": "D"}})
            for variant, data in (("hotness-x-noreport", whamm), ("hotness-dense-x-noreport", dense)):
                folder = f"private/scratch/mr/{t}/{prog}/{variant}"
                os.makedirs(folder)
                with gzip.open(f"{folder}/mem2.bin.gz", "wb") as g:
                    g.write(bytes(data))

    def test_consistent_runs_pass(self):
        self.build()
        self.assertEqual(ea.correct_summary("dev", "cr", "mr", "out.json"), 0)
        with open("out.json") as f:
            out = json.load(f)
        self.assertTrue(out["passed"])
        self.assertEqual(out["counts"]["monitor_pairs_ok"], len(pc.MONITORS))

    def test_planted_probe_memory_difference_is_caught(self):
        self.build(tamper=("hotness", "turbofan"))
        self.assertEqual(ea.correct_summary("dev", "cr", "mr", "out.json"), 1)
        with open("out.json") as f:
            entry = json.load(f)["programs"]["p03"]
        self.assertFalse(entry["controls"]["hotness"]["probe_memory_identical_to_whamm"])
        self.assertTrue(entry["controls"]["instr-coverage"]["ok"])
        self.assertTrue(all(e["ok"] for e in entry["monitors"].values()))

    def test_existing_output_is_never_replaced(self):
        self.build()
        with open("out.json", "w") as f:
            f.write("{}")
        with self.assertRaises(SystemExit):
            ea.correct_summary("dev", "cr", "mr", "out.json")


if __name__ == "__main__":
    unittest.main()

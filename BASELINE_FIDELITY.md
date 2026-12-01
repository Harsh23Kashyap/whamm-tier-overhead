# Baseline fidelity

The Reported, Ours and Tolerance sections were written on 30 Nov 2026, before any instrumented module was timed on this machine. At that point the 100 dev-slice modules had been built (`results/preflight/instrument-dev.json`), and no PolyBench module, instrumented or not, had been run. The Verdict section was added after the runs.

## Reported

The paper's figure is Fig. 8 (346:20), series "Whamm rewriting, jit". It shows the relative overhead Ti/Tu of each monitor on Wizard's single-pass JIT (SPC) on x86-64, for PolyBench/C medium, as violins over three sub-suites. Ti and Tu are whole-process wall times, each the mean of five `hyperfine --runs 1` calls (`runN` in the artifact's `src/run/run-exp.py`), and Ti is measured on the full module, which prints its report at the end. The text gives no numbers for this figure. The released per-program means behind it are in `resources/orig-results/polybench-fmks.csv`.

The same runs carry Wizard's `main:time_us` metric in `polybench-opts.csv`, which is the time spent inside the module's main function (`wizeng.main.v3`). In jit mode Wizard compiles every function before main starts (`X86_64Target.v3`: "pre-compile modules with SPC, fallback to interpreter"), so this metric leaves compilation and engine start-up out. The artifact also ran every monitor built with `--no-report` (rows marked `calc-report`), except instr-coverage and call-graph, which have no such rows. Execution time of a `--no-report` module is the quantity this study's timers measure.

For the five development programs (gesummv, trmm, syr2k, adi and lu, positions 3, 9, 15, 21 and 27 of the artifact's `sorted.txt`), `scripts/released_dev_slice.py` gives the values below (released-output replay; `results/baseline/released-dev-slice.json`). Each value is the geometric mean over the 5 programs.

| Monitor | Fig. 8 measure: whole process, full module | Execution only, `--no-report` module (Wizard `main:time_us`) |
|---|---|---|
| cache-sim | 36.58 | 53.20 |
| hotness | 20.44 | 15.01 |
| icount | 13.68 | 15.56 |
| imix | 10.86 | 11.80 |
| loop-tracer | 8.13 | 7.62 |
| branches | 3.86 | 2.02 |
| basic-blocks | 3.16 | 1.07 |
| instr-coverage | 39.12 | no rows |
| call-graph | 7.94 | no rows |
| mem-access | 410.90 | 668.43 |

Two things limit how precisely these can be matched. First, the uninstrumented gesummv run spends 2.34 ms in main on the Wizard JIT against 15.0 ms for the whole process, and two `--no-report` monitors ran faster than the uninstrumented program there (basic-blocks 0.70, branches 0.89), so single-program values at this length are noisy in the released data. Second, the two measures rank the monitors differently: report flushing makes hotness and basic-blocks much more expensive in the whole-process measure than in execution time.

## Ours

| Setting | Paper | Here |
|---|---|---|
| Engine and compiler | Wizard 25β.2717, single-pass JIT | wasmtime 51.0.0, Winch (baseline compiler). Second engine, reported but not part of the verdict: V8 13.6.233.17 in Node 24.18.0 with `--liftoff-only` |
| ISA and machine | x86-64, two Xeon Platinum 8168 CPUs at 2.70 GHz, 384 GiB | aarch64, Apple M4 Pro (14 cores, 48 GB), macOS (Darwin 25.6.0) |
| Whamm | Artifact build of commit `f7ffe1b10f68` | Built here at `f7ffe1b10f68` with Rust 1.97.1. That commit has no `Cargo.lock`, so dependencies were resolved on 30 Nov 2026 (`environment/whamm-f7ffe1b10f68.Cargo.lock`; wirm is pinned at 1.0.2 by Whamm's manifest) |
| Core and user libraries | Artifact `whamm_core.wasm`, `cache.wasm`, `tracer.wasm` | The same files (sha256 in `READ_COVERAGE.json`), passed with `--core-lib` and `--user-libs` exactly as `setup_whamm_rewrite` does |
| Programs | 29 PolyBench/C medium binaries | The same binaries, development slice of 5 only |
| Monitors | 10 | 9: mem-access is not run. It is outside the study (IDEAS.md), and its released execution ratio (668.43) projects to several minutes per pass of the slice |
| Timing A (primary) | Released `main:time_us`, `--no-report` modules | In process, execution of `_start` only, monotonic clock. Compilation finishes before the timer starts; each run gets a fresh instance. Per cell: 1 warm-up and 10 timed runs. The cell value is the median of the first 5 timed runs, the design's rule; the other 5 serve only to set the repetition rule for the protocol |
| Timing B (secondary) | Fig. 8 measure: whole process, full module, mean of 5 runs | `wasmtime run -C compiler=winch`, full module, wall time of the whole process measured from Python, mean of 5 runs after 1 warm-up, no hyperfine |
| Correctness | Not checked in the artifact | Every full module runs once per tier with its report captured; the report and the program's own output must be byte-identical across tiers, and the program's output must match the uninstrumented run |

## Tolerance

Stated before running. The engines differ, so the targets concern order and rough level, not values.

Timing A on Winch decides the verdict. It uses the 7 monitors that have a released execution value (cache-sim, hotness, icount, imix, loop-tracer, branches, basic-blocks), each summarised as the geometric mean of Ti/Tu over the 5 programs:

- A1. Spearman rank correlation between our 7 values and the released ones is at least 0.71 (for n = 7, the one-sided 5% critical value is 0.714).
- A2. cache-sim is the most expensive of the 7 (released: 53.20, next 15.56).
- A3. basic-blocks and branches are the two cheapest (released: 1.07 and 2.02, next 7.62).
- A4. Level: the geometric mean over the 7 monitors of our value divided by the released one lies between 1/3 and 3.

Within tolerance means A1 to A4 all hold. instr-coverage and call-graph are measured under timing A but have no released counterpart, so they are reported without a target.

Timing B on Winch, 9 monitors against the Fig. 8 measure: Spearman at least 0.60 (n = 9, critical value 0.600), and basic-blocks and branches among our three cheapest. Liftoff under timing A: the same four criteria. Both are reported next to the verdict and do not change it.

If timing A falls outside tolerance, the timer, the modules and the linking are checked first. If the difference stands, it is recorded as a setting difference, and before the seal one of two decisions is written down here: proceed with the discrepancy stated as a limit of the baseline, or switch to the runner-up paper in SELECTION.md. The tolerance is not changed after the runs.

## Verdict

The copy of this file taken before the runs is `results/baseline/BASELINE_FIDELITY.prestated.md` (sha256 `57fdc8020dc31a17305a3c1d61d055c67aa5d699ff1ec34b7acdc769c28524e0`, `results/baseline/fidelity-prestated.json`). Reported and Tolerance are byte-identical to it. Two wording changes were made afterwards: in Ours, a multiplication sign in the machine row became the word "two", and the opening paragraph now says that no PolyBench module, instrumented or not, had been run when the tolerance was written.

Within tolerance, decided on 30 Nov 2026 from `results/baseline/baseline-verdict.json` (`python3 scripts/dev_analyze.py baseline results/baseline/exec-2026-11-30 results/baseline/cli-2026-11-30-run2 results/baseline/released-dev-slice.json results/baseline/baseline-verdict.json`). Label: actual local execution on the development slice. Timing A ran as `results/baseline/exec-2026-11-30/` (110 cells, none failed, 685.5 s of cell time) and timing B as `results/baseline/cli-2026-11-30-run2/` (55 cells, none failed, 219.6 s). Every cell has a gzip receipt and a progress line. The first attempt at timing B failed on a bug in its timer and is kept unused (`results/baseline/cli-2026-11-30.FAILED.md`).

Values are geometric means of Ti/Tu over the 5 programs:

| Monitor | Winch, timing A | Liftoff, timing A | Released, execution only | Winch, timing B | Released, Fig. 8 measure |
|---|---|---|---|---|---|
| cache-sim | 62.64 | 40.53 | 53.20 | 24.68 | 36.58 |
| icount | 16.69 | 38.67 | 15.56 | 7.98 | 13.68 |
| hotness | 10.74 | 4.37 | 15.01 | 11.36 | 20.44 |
| imix | 4.43 | 13.64 | 11.80 | 2.96 | 10.86 |
| loop-tracer | 6.91 | 5.85 | 7.62 | 4.26 | 8.13 |
| branches | 1.36 | 1.35 | 2.02 | 1.75 | 3.86 |
| basic-blocks | 1.15 | 1.23 | 1.07 | 1.89 | 3.16 |
| instr-coverage | 8.56 | 3.28 | no rows | 10.15 | 39.12 |
| call-graph | 1.05 | 1.02 | no rows | 1.31 | 7.94 |

Criteria for timing A on Winch, all met:

- A1: Spearman 0.964 (threshold 0.71). Our order is cache-sim, icount, hotness, loop-tracer, imix, branches, basic-blocks. The released order differs only in that imix and loop-tracer trade places.
- A2: cache-sim is the most expensive, at 62.64.
- A3: basic-blocks (1.15) and branches (1.36) are the two cheapest.
- A4: our values average 0.81 of the released ones (allowed 1/3 to 3).

Reported next to the verdict: Liftoff meets the same four criteria (Spearman 0.893, level 0.87). Timing B meets its two (Spearman 0.867 against 0.60; basic-blocks and branches are among the three cheapest, with call-graph), and its whole-process overheads average 0.42 of the released ones, a level for which no criterion was set.

Run-to-run spread under timing A: the median coefficient of variation of the first 5 timed runs is 0.78% on Winch and 1.03% on Liftoff, and 54 of 55 Winch cells and 52 of 55 Liftoff cells are at or below 5%. The uninstrumented program, timed before and after each program's monitors, moved by at most 3.3% on Winch and 3.8% on Liftoff.

Decision: proceed with timing A as the extension's measure. No discrepancy needs a decision, and nothing here contradicts the paper.

Two development observations, recorded here because they bear on the extension and are not findings:

- The two baseline compilers split the monitor classes in opposite directions. Against Winch, Liftoff makes the global counters dearer (icount 38.67 against 16.69, imix 13.64 against 4.43) and the per-site records cheaper (hotness 4.37 against 10.74, instr-coverage 3.28 against 8.56).
- On Winch, imix has a relative overhead of 4.43 against 16.69 for icount, although both update one global per executed instruction. imix spreads its updates over 15 globals, while icount sends every update to the same one. The static count in `results/dev/m2-codesize-gesummv.json` gives both the same number of added machine instructions per probe on Winch (2.95 and 2.98), so the gap is not in the instruction count. Whether a chain of loads and stores to one address explains it is untested.

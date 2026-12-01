# Protocol: Whamm monitor overhead across compiler tiers

## Status at registration

UNRUN. Locally frozen, not pre-registered. `results/freeze.json` records the sha256 of this file, the runner, the analysis, the control builder, the timers and memory tools, their tests and fixtures, and the lockfiles. The evaluation plans, the evaluation builds and the evaluation analysis refuse to start if the seal is missing or any sealed file has changed (`scripts/protocol_common.py`, which uses `prt.integrity.check_seal` when the toolkit is present and the same check locally otherwise).

Registered on 30 Nov 2026, after stages 1 to 7 and a second pre-seal check on the development slice (`results/dev/PLAN-2.md`). No program of the evaluation cohort has been instrumented, compiled or run on this machine (`results/exposure-ledger.md`). Every measured number in this file comes from the development slice or from the authors' released means; none of them is evidence about the hypothesis.

## Question

When one Whamm-rewritten module moves from the baseline compiler to the optimizing compiler of the same engine, does each inline monitor's cost shrink faster or slower than the program's own run time? And does the probe code Whamm emits cost more than a minimal probe at the same sites and addresses?

## Hypothesis

The paper explains part of the remaining overhead by code quality (Section 5.2.4, 346:22): "A significant portion of the gap for long-running programs is the code quality of Wizard's SPC JIT when compiling complex monitor code. We expect that in another engine with a more optimizing compiler, monitor code speed will approach optimal." Every rewriting number in the paper comes from Wizard, its interpreter or its single-pass compiler (SPC), on x86-64.

Each inline probe does two kinds of work: instructions that compute and address the update, and the load and store of a counter the program never reads. An optimizing compiler can shrink the first. It can remove the second only where it keeps a counter in a register between updates, which is possible for one global incremented through a basic block and not for a per-site record that each pass touches once.

- Code-quality account. If baseline-compiler code quality inflates monitor cost, the optimizing tier cuts the monitor's cost more than the program's time, so K < 1 for every primary monitor.
- State-traffic account. If counter loads and stores set the cost, the optimizing tier speeds up the program more than the monitor, so K > 1, at least for the per-site records (hotness, instr-coverage). K < 1 for the global counters is compatible with this account.
- Tie. K inside [0.80, 1.25]: the tier scales monitor and program alike.

Three secondary checks test the mechanism: M1 compares the global and per-site classes, M2 counts machine instructions per probe, and M3 compares Whamm's probes with a minimal probe at the same sites (Control).

### Contribution, and what this study is not

The searches in IDEAS.md found no study that runs the same rewritten Wasm monitors under the baseline and the optimizing tier of one engine. This study does that for two production engines on aarch64, with a minimal-probe control whose final probe memory is byte-identical to Whamm's.

It does not reproduce the paper's figures: Wizard and Pin need x86-64 Linux. It does not test the wei engine target, Wizard's own compiler, x86-64, or the mem-access monitor. A result against the paper's expectation is reported as a difference in setup (aarch64, Winch or Liftoff in place of the SPC, execution-only timing) and is never the headline.

## Data

### Identities and hashes

- Programs: the 29 PolyBench/C medium binaries of the artifact (github.com/ejrgilbert/oopsla2025-whamm-artifact, commit `e393f5eb6d8292f9291b650c6c8094c987f09eda`, Apache-2.0) and its `sorted.txt` (sha256 `07ec598ce97126693556d7cf4f7b35ce50a9f986553762f0184ce78e53af3c03`).
- Monitors: the artifact's scripts for icount, imix, hotness, instr-coverage, basic-blocks, branches, cache-sim, call-graph and loop-tracer, and its `whamm_core.wasm` (sha256 `d4f47fd078ed727c37b47eb0c06165d679919720b2f1fc18ed216e5f38d81c25`), `cache.wasm` and `tracer.wasm`.
- Whamm at commit `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b`, built here with Rust 1.97.1 (binary sha256 `840591e31e00d145ddeaddd7f6fa27602f6d5a01dedb8d94c021df5e393a8f42`; dependencies in `environment/whamm-f7ffe1b10f68.Cargo.lock`).
- Engines: the wasmtime 51.0.0 Python wheel (`environment/uv.lock`; bundled library sha256 `630a2ffb03cd3b07b9a7f0056b338c08d588e5afc4fdf91cee6ee61fd4a33aa7`) and Node 24.18.0 with V8 13.6.233.17 (binary sha256 `72c18e2eeda260f67a5b2b66e96fa9b5ad82864676ebb54925695d87120cae3f`). wasm-tools 1.263.0 builds the control modules.

`environment/inputs.lock.json` holds the sha256 of all 47 inputs the runs read (42 artifact files and 5 tool binaries). Every plan checks them before it starts. Every module must also match the hash its build log recorded (`results/extension/instrument-eval.json`, `results/extension/controls-eval.json`).

### Inclusion and exclusion

All 24 evaluation programs and all 9 monitors are included. mem-access is excluded, as fixed in IDEAS.md: it had a relative overhead of 342.32 on the released Wizard JIT means and 12 of 29 interpreter timeouts.

A program and monitor pair is excluded from a cell, and counted by reason, when:

- a correctness or memory check fails for it on any tier (Methods);
- a cell it needs is missing, failed or noisy after its retry;
- its relative overhead on the baseline tier is below 1.25;
- its relative overhead on the optimizing tier is at most 1 (k would be zero or negative, with no logarithm).

## Evaluation cohort

### Rule

Fixed at stage 4 and unchanged: the development slice is the programs at positions 3, 9, 15, 21 and 27 of `sorted.txt` (gesummv, trmm, syr2k, adi, lu). The evaluation cohort is the other 24, in `sorted.txt` order: jacobi-1d, trisolv, durbin, bicg, mvt, atax, gemver, doitgen, syrk, covariance, correlation, symm, gemm, 2mm, gramschmidt, nussinov, 3mm, fdtd-2d, jacobi-2d, seidel-2d, heat-3d, cholesky, ludcmp, floyd-warshall. `scripts/protocol_common.py` computes both lists from the positions and refuses a `sorted.txt` without 29 distinct programs.

### Development slice before the seal

The development slice served the Whamm build, the preflight, the baseline fidelity check (BASELINE_FIDELITY.md, within tolerance), the first discriminating-power check (`results/dev/PLAN.md`, P2 failed), the static instruction counts on gesummv (`results/dev/m2-codesize-gesummv.json`) and the second check under this design (`results/dev/PLAN-2.md`; criteria and code hashed before the runs in `results/dev/plan2-prestated.json`). The second check passed all three criteria (`results/dev/check2-verdict.json`):

- Q1: 70 of 70 control modules built and passed their build checks; the three runs had 260, 420 and 320 cells with no failed attempt; correctness passed for 45 of 45 monitor pairs, 15 of 15 control pairs and 5 of 5 dense controls.
- P2r: the projected 95% half-width of log K at 24 programs is at most log 1.25 = 0.223 in all 8 primary cells (0.103 to 0.222).
- C1: 1,363.5 s of cell time, projected to 6,545.0 s for the evaluation cohort.

Development-slice numbers are design data and are never pooled with evaluation results.

### Exposure ledger and leakage boundaries

`results/exposure-ledger.md` lists everything any agent saw before the seal. For the evaluation programs, that is only the released whole-process means of the artifact's two CSVs and summaries computed from them, seen at stages 2 to 4. No evaluation-cohort module exists yet.

- No evaluation plan runs before the seal, and the runner enforces it.
- The analysis code is sealed before any evaluation cell runs.
- Anything changed after evaluation outcomes are seen goes into a dated `AMENDMENT-<n>.md` and a new run directory, and its results are labelled exploratory. The first outputs are kept.

## Methods

### Modules

For each evaluation program, after the seal:

- `scripts/instrument.py --cohort eval` makes the report module and the `--no-report` module of each of the 9 monitors, with the artifact's own `whamm instr` call (`--core-lib whamm_core.wasm`, `--user-libs` for cache-sim and loop-tracer).
- `scripts/minprobe.py batch --cohort eval` makes the control modules described under Control: the minimal-probe module for hotness, instr-coverage and basic-blocks (report and no-report), hotness with dense counters, and copies with every memory exported for the memory check.

Instrumenting gesummv a second time at stage 8 gave the same sha256 for all 9 no-report modules and for 7 of 9 report modules (`results/dev/whamm-determinism.json`). The imix and branches report modules differed only in constants of the report-printing code, and both builds printed byte-identical reports (`results/dev/whamm-determinism-reports.json`).

### Engines and tiers

- wasmtime 51.0.0 in process through the Python wheel, with multi-memory on: Winch (the C API strategy value 2) as the baseline tier and Cranelift as the optimizing tier.
- V8 13.6.233.17 in Node 24.18.0: `--liftoff-only` as the baseline tier and `--no-liftoff` as the optimizing tier, both with `--no-wasm-lazy-compilation`, so every function is compiled before timing starts.

The engine pairs are wasmtime (Winch to Cranelift) and V8 (Liftoff to TurboFan).

### Timing

`scripts/eval_run.py eval-time` runs one cell per program, module variant and tier. The variants are the uninstrumented program three times (base, base-mid, base-post), the `--no-report` modules of the 9 monitors and the 4 control modules: 16 variants on 4 tiers for each of 24 programs, 1,536 cells in all.

- Each cell is one process under `sandbox-exec` with network access denied and an environment of `PATH`, `HOME=/var/empty`, `LANG` and `PYTHONDONTWRITEBYTECODE` only. The module is compiled before any timing.
- 3 warm-up runs, then 7 timed runs, each on a fresh instance; only the call to `_start` is timed, with a monotonic clock (`scripts/wt_time.py`, `scripts/v8_time.mjs`). The cell value is the median of the 7 timed runs.
- A cell whose robust spread, 1.4826 times the median absolute deviation over the median of its timed runs, is above 5% is measured once more into a separate file. The retry counts if its own spread is at most 5%; otherwise the cell is noisy. The first output is kept either way.
- Order: programs in cohort order. Inside a program, "base" comes first, then the 13 module variants in a shuffle seeded with "20261201/time", with "base-mid" after the sixth and "base-post" last. Each variant runs on all 4 tiers back to back, and the tier order rotates with the variant's position.
- Tu, the uninstrumented time of a program on a tier, is the geometric mean of its usable base cells, at least 2 of 3. RO = T / Tu on the same tier. k = (RO_opt - 1) / (RO_base - 1).

### Correctness and memory checks

`eval-correct` runs each report module and the program once per tier, with stdout captured. `eval-memory` runs each `--no-report` module, control and export copy once per tier with `scripts/wt_memory.py` or `scripts/v8_memory.mjs`, which hash every exported memory after `_start` returns. Both tools give every module the same argv[0], because the program copies argv into its own memory. `scripts/eval_analyze.py correct` then checks, per program:

- every cell exits 0 with no trap;
- each monitor's report is byte-identical on all 4 tiers and not empty;
- each `--no-report` module prints what the program prints, and its final program memory (memory 0) has the same sha256 as the uninstrumented run's on the same tier;
- each minimal-probe report is byte-identical to Whamm's on every tier, and the exported probe memories of the minimal-probe copy equal Whamm's byte for byte;
- the dense copy holds, at byte 28 + 4i, the counter Whamm holds at byte 28 + 32i, and every other byte of both probe memories is zero.

On the development slice, all of these held for 45 of 45 monitor pairs, 15 of 15 control pairs and 5 of 5 dense controls (`results/dev/check2-correct.json`).

### Fixed parameters

| Parameter | Value |
|---|---|
| Warm-up and timed runs per cell | 3 and 7 |
| Cell value | median of the 7 timed runs |
| Robust spread limit, retries | 5%, one retry |
| Base cells per program and tier | 3, at least 2 usable |
| Floor on the baseline tier's RO for k | 1.25 |
| Floor on RO for absolute-overhead ratios (M3, S2) | 1.05 |
| Tie margin for K | [0.80, 1.25] |
| Family-wise alpha | 0.05, Holm |
| Bootstrap resamples | 10,000 |
| Seed | 20261201 |
| Usable programs per cell | at least 15 |
| Discordant programs for a directional label | at least 10 |
| Programs free on the optimizing tier, per cell | at most 2 |
| Cell timeout | 1,800 s |

## Control

The strongest equally informed control is the minimal probe from the paper's footnote 9, placed at Whamm's own sites and addresses. For each per-site monitor (hotness, instr-coverage, basic-blocks), `scripts/minprobe.py` takes Whamm's output module and rewrites every per-site sequence into the minimal form at the same record address and memarg:

- counter (hotness, basic-blocks): `i32.const B`, `local.set L`, `local.get L` twice, `i32.load`, `i32.const 1`, `i32.add`, `i32.store` (8 instructions) becomes `i32.const B` twice, then load, add 1 and store (6 instructions);
- flag (instr-coverage): `i32.const B`, `local.set L`, `local.get L`, `i32.const 1`, `i32.store` (5) becomes `i32.const B`, `i32.const 1`, `i32.store` (3).

The control has the information Whamm had (every site, address and count) and drops only the local round trip. The rewrite goes through the pinned wasm-tools text format, and only the code section of Whamm's module is replaced: with no rewrite, a no-report module comes back byte for byte (checked for every no-report source module). The rewriter refuses a module where the probe local is used outside a probe sequence. On gesummv it rewrote 9,898 hotness counters, 9,898 instr-coverage flags and 1,287 basic-blocks counters, which equal the site counts in the reports (`results/dev/m2-codesize-gesummv.json`).

For icount and imix, Whamm already emits the minimal update (`global.get`, `i32.const 1`, `i32.add`, `global.set`), so the control would be Whamm's own module and is not run.

The uninstrumented program on the same tier, timed three times per program, is the reference for every RO. S2 adds a layout control: hotness with each counter moved from B to B/8, so the counters sit in 4-byte slots in record order.

## Primary endpoint

### Definition

Eight cells: engine e in {wasmtime, V8} and primary monitor m in {icount, imix, hotness, instr-coverage}.

K(e, m) = exp(mean of log k(p, e, m) over the usable programs p)

K is the factor by which the monitor's cost per unit of program time changes from the baseline to the optimizing tier. K < 1 means the optimizing tier cut the monitor's cost more than the program's time. Unlike the ratio of relative overheads, K does not shrink toward 1 when overheads are small.

### Numerical target and decision rule

The null value is K = 1 and the tie margin is [0.80, 1.25]. Each cell gets one label:

- tie: the equivalence test rejects |log K| >= log 1.25 after Holm adjustment;
- lower or higher: otherwise, the direction test rejects K = 1 after Holm adjustment and the discordant-pair floor holds; the label is lower when K < 1 (the code-quality direction) and higher when K > 1 (the state-traffic direction);
- inconclusive: anything else, including every case listed under the analysis plan.

When the whole 95% interval lies below 0.80 or above 1.25, the label carries "beyond the margin".

The engine reading follows from the labels:

- code-quality account supported in an engine: all four cells lower;
- state-traffic account supported: hotness and instr-coverage both higher;
- the tier scales monitor and program alike: all four cells tie;
- mixed: anything else, reported cell by cell.

## Analysis plan

All of it is implemented in `scripts/eval_analyze.py endpoints`; its decision logic is tested on synthetic runs with known answers (`tests/test_eval_analyze.py`).

### Independent unit and clustering

The independent unit is the evaluation program, so n is at most 24. Runs inside a cell are repeated measurements of one program, not units. Each primary cell has one value per program. The same programs appear in all eight cells, so the cell tests are dependent; Holm's procedure controls the family-wise error under any dependence. Class summaries (M1) and the pooled K (S1) first average the monitors inside each program and then resample whole programs, so every program counts once.

### Minimum detectable effect and sample size

From the second dev check (`results/dev/discriminating-power-2.json`, design data from 5 programs). SD is the standard deviation of program-level log k. The projected half-width is t(0.975, 23) x SD / sqrt(24). The MDE is the effect in log K that 24 programs detect with 80% power at the Holm worst case (two-sided alpha 0.05/8): (t(1 - 0.05/16, 23) + t(0.80, 23)) x SD / sqrt(24). The last two columns give the number of programs needed to detect K = 1.25 or 0.80 with that power, and to show a tie with 80% power when the true K is 1.

| Cell | Dev K (5 programs) | SD of log k | Projected half-width at 24 | MDE at 24 | Programs for K = 1.25 | Programs for a tie |
|---|---|---|---|---|---|---|
| wasmtime, icount | 0.356 | 0.526 | 0.222 | 0.415 | 75 | 83 |
| wasmtime, imix | 1.312 | 0.432 | 0.182 | 0.341 | 52 | 57 |
| wasmtime, hotness | 0.674 | 0.417 | 0.176 | 0.329 | 49 | 53 |
| wasmtime, instr-coverage | 0.585 | 0.448 | 0.189 | 0.354 | 55 | 61 |
| V8, icount | 0.290 | 0.452 | 0.191 | 0.357 | 56 | 62 |
| V8, imix | 0.410 | 0.463 | 0.196 | 0.366 | 59 | 65 |
| V8, hotness | 2.219 | 0.303 | 0.128 | 0.239 | 28 | 30 |
| V8, instr-coverage | 2.286 | 0.245 | 0.103 | 0.193 | 19 | 21 |

The cohort cannot grow past 24. With 24 programs the design detects a change of K by a factor between 1.21 (exp 0.193, V8 instr-coverage) and 1.51 (exp 0.415, wasmtime icount). Seven of the eight dev estimates are larger than their MDE in log terms; wasmtime imix (|log 1.312| = 0.272 against 0.341) is not, so that cell may well end inconclusive. A tie reaches 80% power only in the V8 instr-coverage cell (21 programs needed). In the other seven cells, a result that rejects neither test is inconclusive and is never reported as a tie. A standard deviation estimated from 5 programs is itself uncertain, so the projections can be far off.

### Discordant-pair floor

Each program gives a paired comparison in each cell: the monitor's cost share on the baseline tier against the optimizing tier. The pair is discordant when the two tiers disagree beyond run-to-run noise: log k keeps the same sign for every choice of each cell's value within its 7 timed runs. With RO_high = (slowest monitor run) / Tu_min and RO_low = (fastest monitor run) / Tu_max, where Tu_min and Tu_max use each base cell's fastest and slowest run, the pair is discordant-lower when (RO_opt,high - 1) / (RO_base,low - 1) < 1 and discordant-higher when (RO_opt,low - 1) / (RO_base,high - 1) > 1.

A lower or higher label needs at least 10 discordant programs on the estimate's side, more than on the other side, and an exact two-sided sign test over the discordant programs with p < 0.05. Without these, the cell is inconclusive.

### Equivalence margin for a tie

The margin is [0.80, 1.25] for K, |log K| < 0.223. Inside it, RO - 1 on the optimizing tier is within a factor of 1.25 of RO - 1 on the baseline tier. The margin is symmetric in log terms and is the 0.80 to 1.25 range used for bioequivalence. It replaces the tie band [0.91, 1.10] of IDEAS.md, which 24 programs could not resolve (first check, P2). A tie is shown by two one-sided tests at alpha 0.05 each, Holm-adjusted over the eight cells.

### Method

For each cell, x(p) = log k(p, e, m) over the usable programs. A percentile bootstrap draws 10,000 samples of n programs with replacement and takes the mean of each, theta*.

- 95% interval: the 251st and 9,750th of the sorted theta*.
- Direction test: p = min(1, 2 (min(#{theta* <= 0}, #{theta* >= 0}) + 1) / 10,001).
- Equivalence test: p = max(#{theta* <= -log 1.25} + 1, #{theta* >= log 1.25} + 1) / 10,001.
- Holm's step-down adjustment runs separately over the eight direction p-values and over the eight equivalence p-values, each family at alpha 0.05.

### Seeds

Python's `random.Random` is seeded with a string. Every bootstrap stream uses "20261201/<analysis>/<cell>" (for example "20261201/primary/median/wasmtime/icount"), and the order of each plan uses "20261201/<plan kind>" ("20261201/time" for the timing plan). Given the same cell files, the analysis gives the same numbers.

### What counts as inconclusive

A primary cell is inconclusive when any of these holds:

- fewer than 15 usable programs;
- 3 or more programs excluded because the monitor cost nothing measurable on the optimizing tier (RO_opt at most 1), since dropping them would bias K upward;
- neither the direction test nor the equivalence test rejects after Holm;
- the direction test rejects but the discordant-pair floor fails.

Below these floors no result is favourable. When a study-level failure (Failure handling) applies to an engine or a monitor, its cells are reported as failed whatever their label; the analysis writes the failure flags next to the labels.

### Sensitivity analyses

These are reported next to the primary result and never upgrade a label. If one of them disagrees with the primary label in direction, the findings say so beside the result.

- Student t on the program-level log k (df = n - 1), with the same floors, Holm and margin.
- Cell value as the mean of the 7 timed runs instead of the median.
- Programs whose three base cells on either tier of the engine differ by more than a factor of 1.10 removed.
- Leave-one-program-out range of K.

## Secondary measures

Secondary results are Holm-adjusted where they carry a test and descriptive otherwise.

- M1, class contrast. For each engine, D(p) = mean log k of hotness and instr-coverage minus mean log k of icount and imix, over programs usable in all four, with a bootstrap interval; Holm over the 2 engines. From the static counts (M2), the code-quality account predicts D < 0 in wasmtime and D > 0 in V8.
- M2, instructions per probe. Measured before the seal on gesummv for all four tiers (`results/dev/m2-codesize-gesummv.json`). From Winch to Cranelift the per-site probes lose 10.28 (hotness) and 7.57 (instr-coverage) machine instructions and the global counters 0.95 (icount) and 0.80 (imix). From Liftoff to TurboFan, icount loses 1.15, while imix gains 4.75, hotness 3.49 and instr-coverage 1.61. The counts are whole-module differences, and TurboFan's uninstrumented module is 5.4 times the size of Cranelift's, so the V8 prediction is weak. M2 is not repeated on the evaluation cohort.
- M3, footnote-9 control. G(t, m) = exp(mean of log((T_Whamm - Tu) / (T_min - Tu))) for hotness and instr-coverage on each of the 4 tiers, over programs whose Whamm and control modules both pass every check and have RO of at least 1.05, with a bootstrap interval; Holm over the 8 values (basic-blocks is reported without a test). Two readings per engine and monitor: Whamm's sequence costs time on the baseline tier when the Holm-adjusted test rejects G = 1 with G > 1, and Whamm's code approaches the minimal probe on the optimizing tier when the upper 95% bound of G is at most 1.10. When both hold, the emitter change in IDEAS.md (idea 4) is the next step. The control's own K and the ratio K_Whamm / K_min, with an interval, show whether the minimal probe scales across tiers like Whamm's.
- S1. K with its interval for all 9 monitors in both engines, basic-blocks also with the floor at 1.05, the pooled K over the four primary monitors, and the geometric-mean RO of every monitor and control on every tier. Descriptive.
- S2, layout. For hotness on each tier, L = exp(mean of log((T_min - Tu) / (T_dense - Tu))), with an interval: the cost of Whamm's 32-byte records over 4-byte counters at the same sites. Descriptive.
- S3, compile time. For each tier and module variant, the median compile time over programs, the median ratio of optimizing to baseline compile time, the median number of executions after which the optimizing tier's extra compile time is repaid, and the number of programs where it never is. From the timers' compile measurements. Descriptive.
- S6. K of each primary cell by thirds of the cohort, 8 programs each, ranked by Tu on Winch. Descriptive, because Section 5.2.4 speaks of long-running programs.

Two secondary measures of IDEAS.md are dropped. S4 (Pulley) is out because P3 found that Pulley to Winch does not reproduce the released interpreter-to-JIT class order, so Pulley would not test the paper's interpreter result. S5 (the handwritten Wirm monitors) is out because their code has no license and needs a separate private build. The budget goes to the clean rerun instead.

## Costs

The second dev check used 148.3 s, 200.0 s and 1,015.2 s of cell time for its correctness, memory and timing runs, 1,363.5 s in all. The dev programs are every sixth program of the sorted order, so the projection for the 24 evaluation programs is 24/5 of that: 6,545.0 s, 1.8 hours (`results/dev/check2-verdict.json`). Instrumenting 432 modules and building 336 control modules adds about 381 s and 72 s at the dev rates (79.4 s for 90 modules, `results/preflight/instrument-dev.json`; 14.9 s for 70 modules, `results/dev/controls-dev.json`). The clean rerun costs the same again. Each fits the plan's limit of 4 hours per run.

Disk: the dev correctness run kept 77 MB of report captures for 5 programs (`du`, 30 Nov 2026), so the evaluation run should add about 0.4 GB of captures and about 0.1 GB of modules. The package holds 762 MB now, under its 3 GB cap.

Cell time is summed from `progress.jsonl` and reported with the results (F5).

## Stopping rules

- No interim analysis. The analysis runs once, after `eval-correct`, `eval-memory` and `eval-time` have finished, and no result stops a run early.
- An interrupted run continues with `python3 scripts/eval_run.py --resume <run_dir>`, which refuses if the plan, the tools, the seal or any module hash changed. Otherwise the attempt is kept as failed and a new run directory starts.
- Heavy runs go through `prt heavy`, which waits while free disk is under 10 GB.
- If the timing run's cell time passes 4 hours, the run is finished and reported with F5 set, and the over-budget time is stated beside every result.

## Rerun tolerance

The clean rerun (stage 11) uses a fresh copy of the package with the sealed files, the lockfiles and `results/freeze.json`, a new virtual environment from `environment/uv.lock` with caches disabled, and the same Whamm binary and artifact files, copied and checked against `environment/inputs.lock.json` rather than rebuilt. It repeats every evaluation command into new directories.

Exact match is required for:

- the sha256 of every no-report module and of every control module built from one;
- every report and stdout hash, and every memory hash and dump;
- every correctness flag, and the list of pairs excluded for correctness.

Report modules, and the minimal-probe report modules built from them, may differ in sha256 between builds, as imix and branches did on gesummv (Methods); for them the report output must match instead.

Within tolerance:

- the label of each of the 8 primary cells must be the same;
- for each primary cell with at least 15 usable programs, |log K_rerun - log K_first| is at most 0.10;
- the number of usable programs per primary cell is within 2;
- for each M3 value, |log G_rerun - log G_first| is at most 0.10;
- the geometric-mean RO of each monitor and tier is within a factor of 1.10.

Run times, cell seconds, timestamps, receipts, retry counts and p-values are not compared directly; the tests are compared through the labels. A label that changes is a mismatch, reported in `results/rerun.json` and next to that cell's result. The dev check gives the scale of run noise: 13 of 320 timing cells needed a retry and 4 stayed noisy.

## Failure handling

Study-level failures, computed by the analysis (`failure_conditions`):

- F1: fewer than 15 programs have usable uninstrumented cells on all 4 tiers. The study fails; the package becomes an execution kit and SELECTION.md names the fallback paper.
- F2: in an engine, more than 25% of the program and primary-monitor pairs have a noisy or failed monitor cell on either of its tiers. That engine's cells are reported as failed.
- F3: a primary monitor fails a correctness or memory check for more than 25% of programs. Its cells are reported as failed.
- F4: the control check fails for more than 25% of the programs where Whamm's module passes. M3 is not reported; a single failing program is excluded from M3 and named.
- F5: the timing run uses more than 4 hours of cell time (Stopping rules); the cell time of the other two runs is reported in `results/extension/correct.json`.

Below the study level:

- Whamm fails on a program and monitor: that pair's cells are skipped (the runner records the missing module) and the pair is excluded. `minprobe.py batch` exits nonzero and names the failed jobs.
- A cell fails, times out or stays noisy after its retry: the pairs that need it are excluded and counted. A failed base cell leaves Tu to the other two.
- Any change of code, plan or input after the seal: a dated `AMENDMENT-<n>.md` saying what changed and why, a new run directory, the first outputs kept, and later results labelled exploratory.

## Validation scope

A separate agent writes `validate/` from the raw cell files, `progress.jsonl`, the build logs, this protocol and the paper's metric definition (Ti/Tu), and does not import `scripts/` (checked by `prt gate validation --producer protocol_common eval_analyze eval_run minprobe`). It recomputes:

- cell medians, robust spreads and the retry choice; Tu, RO, k, the exclusions and K;
- bootstrap intervals with its own implementation and seed, within 0.03 of the producer's bounds in log terms; Holm, the equivalence tests, the discordance envelopes, the sign tests and the labels exactly;
- the correctness and memory flags from the hashes, and the dense counters from the dumps;
- G, L and the M1 contrast.

It must reject planted corruptions: two programs' monitor cells swapped, a tier label changed in a cell file, one timed run scaled, a program dropped, a cell duplicated, a report hash altered and a memory hash altered.

## Application and publication boundary

Whamm at `f7ffe1b10f68` has no license file, so its binary, the modules it emits, the control modules derived from them, the captured reports and the memory dumps stay under `private/` and are never published. Publishable: the numbers in `results/`, this protocol, the scripts, tests and fixtures written for this package, and the artifact files by name and hash (Apache-2.0). Raw files from before 21:20 on 30 Nov 2026 hold absolute local paths and are left out of any public copy or scrubbed first (FEASIBILITY.md).

## Changes from IDEAS.md made before the seal

All of these were fixed after looking only at development-slice data.

- Primary endpoint: one pooled K per engine became eight cells, one per engine and primary monitor. P2 failed for the pooled K, and on the dev slice the monitors move apart even inside the global class (wasmtime: icount 0.356, imix 1.312).
- Tie band [0.91, 1.10] became the margin [0.80, 1.25], with two one-sided tests; the decision bands became Holm-adjusted tests with a discordant-pair floor.
- The floor on the baseline tier's RO rose from 1.05 to 1.25, and basic-blocks (dev RO 1.07 to 1.19 per tier in the second check) moved to the secondary measures.
- Cells: 1 warm-up and 5 timed runs with a coefficient-of-variation limit became 3 warm-ups and 7 timed runs with a robust-spread limit and one retry, because some cells started slow (`results/dev/PLAN.md`) and a median cell value calls for a median-based spread; the uninstrumented program is now timed three times per program and tier.
- The interval resamples programs only. The two-level bootstrap of the first check counted run noise twice, since each program's value already contains it.
- New checks: final program memory equal to the uninstrumented run's, and the control's probe memory equal to Whamm's.
- The footnote-9 control now also covers instr-coverage flags and basic-blocks; the dense layout moves each counter from B to B/8.
- S4 and S5 were dropped (Secondary measures).
- The GAP.md failure rule on spread now uses the share of pairs with a noisy or failed cell after the retry (F2).

## Commands

Run from the package folder after the seal. None of the evaluation commands below has been run.

```
mkdir -p results/extension
python3 scripts/instrument.py results/extension/instrument-eval.json --cohort eval --monitors icount,imix,hotness,instr-coverage,basic-blocks,branches,cache-sim,call-graph,loop-tracer
python3 scripts/minprobe.py batch --cohort eval --log results/extension/controls-eval.json
(cd ../../toolkit && python3 -m prt heavy -- python3 ../projects/wasm-monitor-overhead-across-compiler-tiers/scripts/eval_run.py eval-correct ../projects/wasm-monitor-overhead-across-compiler-tiers/results/extension/eval-correct-1)
(cd ../../toolkit && python3 -m prt heavy -- python3 ../projects/wasm-monitor-overhead-across-compiler-tiers/scripts/eval_run.py eval-memory ../projects/wasm-monitor-overhead-across-compiler-tiers/results/extension/eval-memory-1)
(cd ../../toolkit && python3 -m prt heavy -- python3 ../projects/wasm-monitor-overhead-across-compiler-tiers/scripts/eval_run.py eval-time ../projects/wasm-monitor-overhead-across-compiler-tiers/results/extension/eval-time-1)
python3 scripts/eval_analyze.py correct eval results/extension/eval-correct-1 results/extension/eval-memory-1 results/extension/correct.json
python3 scripts/eval_analyze.py endpoints eval results/extension/eval-time-1 results/extension/correct.json results/extension/analysis.json
```

Checks before and after:

```
environment/.venv/bin/python -m unittest discover -s tests
(cd ../../toolkit && python3 -m prt check-seal ../projects/wasm-monitor-overhead-across-compiler-tiers)
```

## Unrun

Everything below is unrun. The commands for the extension are under Commands.

- The extension run (stage 9): instrumentation and control modules for the 24 evaluation programs, the three evaluation plans and both analysis steps.
- Separate validation (stage 10), the clean rerun (stage 11) and the findings (stage 12).
- The Kiro protocol panel that the plan puts before the seal. The orchestrator batches it per wave; this stage did not run it.
- S4 (Pulley), S5 (Wirm), M2 on the evaluation programs, and mem-access, which are out of this protocol.

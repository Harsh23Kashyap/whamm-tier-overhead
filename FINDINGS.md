# Findings: Whamm monitor overhead across compiler tiers

Written on 1 Dec 2026 from the sealed runs of 30 Nov to 1 Dec 2026 (`results/extension/`), the separate validation (`results/extension-validation.json`) and the clean rerun (`results/rerun.json`, with its disposition in `results/rerun-disposition.json`). Each section states its evidence label. Claim ids (C1 to C35) refer to `claims.json`, and `CLAIMS.md` lists them with their evidence.

The question (C1): when one Whamm-rewritten module moves from an engine's baseline compiler to its optimizing compiler, does each inline monitor's cost shrink faster or slower than the program's own run time?

The measure is K (C27). For each program, k = (RO_opt - 1) / (RO_base - 1), where RO is the instrumented run time over the uninstrumented run time on the same tier, and K is the geometric mean of k over the usable programs. K below 1 means the optimizing tier cut the monitor's cost by more than it cut the program's time. K above 1 means the program sped up more than the monitor did. The tie margin is 0.80 to 1.25. A cell is labelled lower or higher only when a Holm-adjusted bootstrap test rejects K = 1 and at least 10 programs moved beyond run-to-run noise on the estimate's side, with an exact sign test below 0.05 (C28). Everything else is inconclusive.

icount and imix count in Wasm globals. hotness and instr-coverage write one record per probe site in a separate memory. These are the four primary monitors.

## Primary result

Label: actual local execution, separately implemented local validation. Seven of the eight cells are also fresh reproduced; the wasmtime instr-coverage cell is not. Programs: the 24 PolyBench/C medium programs of the evaluation cohort, fixed by position before any of them was instrumented (C32). Each cell has 23 usable programs of 24. jacobi-1d is out of all 8 cells in the first run, because its uninstrumented runs took only 52 to 198 microseconds and too few of its uninstrumented cells met the 5% spread limit on Cranelift (0 of 3) and TurboFan (1 of 3) (C24).

"Moved lower / higher" counts the programs whose k stays below or above 1 for every choice of each cell's value within its 7 timed runs. The control column is the minimal probe at Whamm's own sites and addresses (next section). For icount and imix Whamm already emits the minimal update, so there is no separate control.

| Engine, monitor | K (95% interval) | Usable programs | Moved lower / higher | Label | Clean rerun | Control K (minimal probe, descriptive) |
|---|---|---|---|---|---|---|
| V8, icount | 0.298 (0.266 to 0.329) | 23 of 24 | 23 / 0 | lower, beyond the margin | 0.293, lower, 24 programs | none needed |
| V8, imix | 0.382 (0.320 to 0.434) | 23 of 24 | 23 / 0 | lower, beyond the margin | 0.387, lower, 24 programs | none needed |
| V8, hotness | 2.119 (1.938 to 2.311) | 23 of 24 | 0 / 23 | higher, beyond the margin | 2.131, higher, 24 programs | 2.144 |
| V8, instr-coverage | 2.238 (2.050 to 2.435) | 23 of 24 | 0 / 23 | higher, beyond the margin | 2.255, higher, 23 programs | 2.294 |
| wasmtime, icount | 0.453 (0.354 to 0.556) | 23 of 24 | 22 / 0 | lower, beyond the margin | 0.471, lower, 24 programs | none needed |
| wasmtime, imix | 1.531 (1.204 to 1.872) | 23 of 24 | 2 / 19 | higher | 1.592, higher, 24 programs | none needed |
| wasmtime, hotness | 0.838 (0.696 to 0.997) | 23 of 24 | 13 / 8 | inconclusive | 0.867, inconclusive, 24 programs | 1.336 |
| wasmtime, instr-coverage | 0.740 (0.586 to 0.897) | 23 of 24 | 15 / 5 | lower (first run only) | 0.764, inconclusive, 24 programs: the clean rerun did not match | 1.689 |

V8, Liftoff to TurboFan (C3, C4). The optimizing tier cut the global counters' cost per unit of program time to 0.30 (icount) and 0.38 (imix) of its Liftoff value, and raised the per-site monitors' to 2.12 (hotness) and 2.24 (instr-coverage) times its Liftoff value. In each of the four cells all 23 programs moved in the estimate's direction beyond run-to-run noise, every interval lies outside the tie margin, and the Holm-adjusted direction tests give p 0.0016. The clean rerun matched all four labels, with K within 0.016 in log terms. The instr-coverage cell includes symm, whose report module differed between the two runs (AMENDMENT-1, under the control result); its timed modules did not.

wasmtime, Winch to Cranelift (C5, C6). icount's cost share fell to 0.45 of its Winch value and imix's rose to 1.53 times. hotness, at 0.84, is inconclusive under the precision floor: its direction test rejects K = 1 (Holm-adjusted p 0.044), but only 21 programs moved beyond noise and they split 13 lower and 8 higher (sign test p 0.383), so the discordant-pair floor fails. It stayed inconclusive in the clean rerun, where neither test rejected (14 lower, 9 higher).

The wasmtime instr-coverage label is not robust (C6). The first run labelled it lower: K 0.740 over 23 programs, 15 programs lower and 5 higher, sign test p 0.041. The clean rerun did not match: K 0.764 (0.610 to 0.924) over 24 programs, 15 lower and 7 higher, sign test p 0.134, which leaves the cell inconclusive under the same floor. The direction test rejected K = 1 in both runs (Holm-adjusted p 0.0036 and 0.0064), so the estimate stayed below 1 and only the label moved. It sits at the sign-test floor, and no conclusion in this package rests on it. For symm in this cell, see the AMENDMENT-1 note under the control result.

Engine readings under the sealed rule (C7): V8's result is the one the state-traffic account predicts (both per-site monitors higher), and wasmtime's is mixed. Both readings are the same in the clean rerun. The code-quality reading, which needs all four monitors lower in an engine, holds in neither engine. The section "Difference in setup from the paper" puts this next to the paper's own expectation.

An example (C29, label fresh reproduced): with Whamm's hotness monitor a program took 5.03 times as long as without it under Liftoff and 9.36 times as long under TurboFan (geometric means over 24 and 23 programs). With icount it took 44.97 and 14.07 times as long. All 52 such geometric means were within a factor of 1.10 in the clean rerun.

## Control result: the footnote-9 minimal probe

Label: actual local execution, separately implemented local validation; the tested hotness and instr-coverage values are fresh reproduced. The control rewrites each of Whamm's per-site probes into the minimal form at the same record address and memarg (C20). A counter update becomes the record address pushed twice, a load, an add of 1 and a store (6 Wasm instructions instead of 8), and a coverage flag becomes the address, the value 1 and a store (3 instead of 5). The control keeps every site and count and drops only Whamm's round trip of the record address through a local. Its final probe memory equalled Whamm's byte for byte in 72 of 72 program and monitor pairs. G is the ratio of absolute overheads, (T_Whamm - Tu) / (T_min - Tu), as a geometric mean over programs with RO of at least 1.05 for both modules.

| Monitor | Winch | Cranelift | Liftoff | TurboFan |
|---|---|---|---|---|
| hotness | 1.608 (1.514 to 1.706), 24 programs | 0.999 (0.994 to 1.004), 23 | 1.015 (1.005 to 1.026), 24 | 1.000 (0.994 to 1.006), 23 |
| instr-coverage | 2.255 (2.085 to 2.438), 24 | 0.979 (0.930 to 1.008), 23 | 1.021 (1.009 to 1.034), 24 | 0.998 (0.988 to 1.007), 23 |
| basic-blocks, descriptive, no test | 1.584 (1.351 to 1.823), 20; the clean rerun did not match (2.000) | 0.962 (0.726 to 1.262), 19 | 1.559 (1.040 to 2.171), 17; the clean rerun did not match (1.776) | 1.006 (0.874 to 1.138), 19 |

- Optimizing tiers (C8). Whamm's per-site probes cost what the minimal probe costs on Cranelift and on TurboFan: G is 0.98 to 1.00, and every interval lies inside 0.93 to 1.01. None of the four values differs from 1 after Holm adjustment.
- Baseline tiers (C9). Whamm's sequence costs more than the minimal probe: 1.61 times (hotness) and 2.25 times (instr-coverage) the minimal probe's absolute overhead on Winch, and 1.015 and 1.021 times on Liftoff. Holm-adjusted over the 8 tested values, p is 0.0016 for both monitors on Winch, and 0.011 and 0.006 on Liftoff.
- Reading (C10). Under the sealed rule, all four engine and monitor pairs point to Whamm's emitter, which passes each record address through a local, as the next thing to change (IDEAS.md, idea 4). On Liftoff the excess over the minimal probe is only 1.5% and 2.1% (G 1.015 and 1.021), so for V8 the reading rests on a small effect.
- Clean rerun. The 8 tested values matched within 0.028 in log terms (Winch 1.601 and 2.319, Cranelift 0.999 and 0.994, Liftoff 1.009 and 1.019, TurboFan 1.003 and 1.001), and the readings are unchanged. basic-blocks G did not match on Winch (1.584 against 2.000, log gap 0.234) or on Liftoff (1.559 against 1.776, gap 0.130). basic-blocks is descriptive in the protocol, its G values rest on 16 to 21 programs, and no conclusion here rests on them.
- How the control scales across tiers (C11, descriptive). The minimal probe's own K is above 1 in both engines: 1.34 (hotness) and 1.69 (instr-coverage) in wasmtime, and 2.14 and 2.29 in V8, over 23 programs; these four values have no interval. Whamm's K over the control's K is 0.63 (0.59 to 0.67) and 0.44 (0.41 to 0.47) in wasmtime, and 0.99 (0.98 to 1.00) and 0.98 (0.96 to 0.99) in V8. In V8, Whamm's per-site monitors scale like the minimal probe. In wasmtime, Whamm's per-site K is well below the minimal probe's because the local round trip costs time on Winch (G 1.61 and 2.25) and Cranelift removes that cost. Whamm's own wasmtime per-site labels are inconclusive (hotness) and not robust (instr-coverage), so for these two monitors the wasmtime result is the ratio to the minimal probe. The clean rerun gave minimal-probe K of 1.39, 1.78, 2.14 and 2.29; no sealed rule compares these.
- AMENDMENT-1, beside the instr-coverage rows (C15). For symm with instr-coverage, 1 of 5 builds of Whamm's report module dropped 3 of 10,176 probe sites, and that build is the one the first run used. The timed no-report module and the control built from it hold all 10,176 sites and are byte-identical in both runs, so the instr-coverage K and G values do not depend on it. The report printed for this pair in the first run counts 3 fewer sites than the timed module executes. The clean rerun's report module had all 10,176 sites, so its reports did not match the first run's on any of the four tiers. Run again in the rerun's environment, the first run's two report modules printed the first run's reports (`results/rerun-1/report-check.json`, authored diagnostic), so the difference comes from Whamm's build and not from the engines.

## Mechanism checks and secondary measures

- M1, class contrast (C19; actual local execution). Over the 23 programs usable in all four primary cells, the per-site class's k divided by the global class's k, averaged in log terms, is 0.945 (0.909 to 0.994) in wasmtime and 6.46 (6.01 to 7.04) in V8, with Holm-adjusted p 0.032 and 0.0004. These are the signs that the static instruction counts per probe (M2, C18) predicted for the code-quality account, but in wasmtime the contrast is small: from Winch to Cranelift the per-site probes lose 10.28 and 7.57 machine instructions against 0.95 and 0.80 for the global counters (gesummv, development slice, design data). The protocol called the V8 prediction weak, because its counts are whole-module differences. K_global and K_per_site in `analysis.json` average over each class's own programs; in the first run both sets are the same 23 programs (V8: 0.337 and 2.177; wasmtime: 0.833 and 0.787). The clean rerun gave ratios of 0.940 and 6.51. No sealed rule compares M1, and in the rerun the V8 class means use 24 programs for the global class and 23 for the per-site class.
- S1, other monitors (C26; descriptive). cache-sim K is 0.81 (0.69 to 0.94) in wasmtime and 1.17 (1.07 to 1.27) in V8, over 23 programs. loop-tracer is 0.98 (0.84 to 1.14) and 1.12 (0.99 to 1.24). branches is 0.43 (19 programs) and 0.55 (17 programs); its script counts `br_if` only (GAP.md), so it is not the paper's branch monitor. basic-blocks has 2 and 13 programs above the 1.25 floor and is not interpreted; with the floor at 1.05 it gives 0.67 (0.52 to 0.83) and 0.47 (0.33 to 0.67) over 20 programs. call-graph has 1 usable program per engine and is not interpreted. The pooled K over the four primary monitors is 0.81 (0.65 to 0.98) in wasmtime and 0.86 (0.77 to 0.94) in V8; it averages monitors that move in opposite directions and is not a finding.
- S2, layout (C34; descriptive). The minimal probe with Whamm's 32-byte records costs 1.16 times (Winch) and 1.08 times (Liftoff) the absolute overhead of the same probe with dense 4-byte counters, and 1.41 times (Cranelift) and 1.32 times (TurboFan), over 23 or 24 programs. The layout costs more on both optimizing tiers than on either baseline tier.
- S6, by thirds of the cohort ranked by uninstrumented Winch time (C30; descriptive; 7 or 8 programs per third, below the 15-program floor). In V8 every cell keeps its direction in all three thirds (hotness 2.03, 2.32, 2.00). In wasmtime K grows with program length in all four cells, for example hotness 0.66, 0.85, 1.02 and imix 1.19, 1.62, 1.80. Section 5.2.4 of the paper speaks of long-running programs, and on the longest third the per-site cost share barely changes from Winch to Cranelift (hotness 1.02, instr-coverage 0.90).
- Sensitivity (C35). The four sensitivity analyses fixed in the protocol (a t test, the mean of runs instead of the median, removing programs whose uninstrumented times differ by more than a factor of 1.10, and leaving one program out) keep every one of the 8 estimates on the same side of 1. In the first run the t test gives the same 8 labels. In the clean rerun its label for wasmtime instr-coverage changed as the primary label did.
- S3, compile time: computed in `analysis.json`, outside the validation scope and not compared in the rerun, so it is not reported here.

### Where K comes from: an authored diagnostic

Label: authored diagnostic, exploratory. It was written after the results were seen and is not separately validated. `scripts/diag_absolute_overhead.py` uses the sealed analysis code to split each program's k into two factors: the program's own speedup from the baseline to the optimizing tier, and the change in the monitor's absolute overhead (T - Tu). It reproduces every sealed k to within 6e-16 in log terms. Outputs: `results/diagnostics/absolute-overhead-first-run.json` and `results/diagnostics/absolute-overhead-rerun-1.json`.

| Engine (programs) | Uninstrumented speedup | Absolute overhead, optimizing over baseline: icount, imix, hotness, instr-coverage | Minimal probe: hotness, instr-coverage |
|---|---|---|---|
| V8 (23) | 2.24 | 0.13, 0.17, 0.95, 1.00 | 0.96, 1.03 |
| wasmtime (23) | 2.74 | 0.17, 0.56, 0.31, 0.27 | 0.49, 0.62 |

In V8 (C12), TurboFan cut the global counters' absolute overhead to 0.13 and 0.17 of its Liftoff value in all 23 programs, but left the per-site monitors' absolute overhead almost where it was: it fell in 18 of 23 programs for hotness and in 13 of 23 for instr-coverage. In wasmtime (C13), Cranelift cut every primary monitor's absolute overhead in all 23 programs. The clean rerun gives the same split: V8 2.25, then 0.13, 0.17, 0.95 and 1.00; wasmtime 2.82, then 0.17, 0.56, 0.31 and 0.27. This split cannot tell whether the per-site cost that TurboFan leaves is the probes' own loads and stores or optimizations of the program's code that the probes prevent.

## Correctness

Label: actual local execution, separately implemented local validation (C14). 216 of 216 monitor pairs, 72 of 72 minimal-probe pairs and 24 of 24 dense-layout controls passed on all four tiers. Every module exited 0 with no trap, each report was byte-identical across the four tiers, each no-report module printed what the program prints, and its final program memory had the same sha256 as the uninstrumented run's. Every correctness flag matched in the clean rerun. The clean rerun did not match on 8 of 3,264 report and stdout hashes, all of them the symm instr-coverage reports described under AMENDMENT-1.

## Validation and the clean rerun

- Separate validation (C31; separately implemented local validation). `validate/validate_extension.py` recomputed the analysis from the raw cell files, logs and dumps without importing producer code: 40 of 40 checks held, with 0 differences in deterministic values and 67 bootstrap intervals within 0.03 in log terms of its own (largest gap 0.0103), and it rejected 15 of 15 planted corruptions. Its author worked in a separate context but had read the run summary first, so this is not independent replication.
- Clean rerun (C16, C17; label clean rerun). A fresh copy of the 25 sealed files and a new environment built from the lockfiles, on the same laptop with the same binaries, ran every evaluation command again from 04:22 to 06:06 on 1 Dec 2026. It matched every timed module hash, every memory hash and dump, every correctness flag, 7 of the 8 labels, all 8 K values within 0.10 in log terms (largest gap 0.039), the usable-program counts within 2, the 8 tested G values within 0.028 and all 52 geometric-mean relative overheads within a factor of 1.10 (largest 1.032).
- The clean rerun did not match on 3 of its 12 sealed rules: the wasmtime instr-coverage label, the symm instr-coverage reports, and the descriptive basic-blocks G on Winch and Liftoff. Under the orchestrator's decision of 1 Dec 2026, the non-match is reported as found and the rerun is not repeated (`results/rerun-disposition.json`). The affected claims are C6, C14, C15 and C16, and none of them is labelled fresh reproduced.

## What failed

- The code-quality reading of the primary endpoint (all four monitors lower in an engine) failed in both engines.
- The clean rerun did not match on 3 of 12 rules (previous section).
- Whamm's report mode was not deterministic for one pair: 1 of 5 builds of symm's instr-coverage report module dropped 3 sites, and the control build check failed on it (AMENDMENT-1).
- Before the seal, the first discriminating-power check failed its precision criterion (P2): a pooled K per engine could not resolve the planned tie band at 24 programs. The design changed to eight cells and the 0.80 to 1.25 margin before any evaluation program ran (`results/dev/PLAN.md`, PROTOCOL.md).
- The first whole-process baseline attempt failed on a timer bug and is kept unused (`results/baseline/cli-2026-11-30.FAILED.md`).
- Validator v1 stopped with a RecursionError on the rerun outputs, in the walk that checks every field was compared. v2 changes only that walk and gives the same results as v1 on the first run.
- In the first timing run, 41 cells needed their one retry and 10 stayed noisy, 7 of them on jacobi-1d and none of them a primary-monitor cell (C33).

## Methods and limits

### Setup

- Paper: E. Gilbert, M. Schneider, Z. An, S. Thalanki, W. Bowman, A. Y. Bai, B. L. Titzer and H. Miller, "Debugging WebAssembly? Put Some Whamm on It!", PACMPL 9 (OOPSLA2), Article 346, 2025.
- Inputs: the artifact's 29 PolyBench/C medium binaries and monitor scripts (commit `e393f5eb6d82`), Whamm at the artifact's commit `f7ffe1b10f68` built here, and 47 inputs pinned by sha256 in `environment/inputs.lock.json`.
- Engines (C2): wasmtime 51.0.0 through its Python wheel (Winch, then Cranelift) and V8 13.6.233.17 in Node 24.18.0 (`--liftoff-only`, then `--no-liftoff`, both with `--no-wasm-lazy-compilation`).
- Timing: only the call to `_start` of each no-report module, in process, after compilation, with 3 warm-up and 7 timed runs per cell on fresh instances, the median as the cell value, a 5% robust-spread limit with one retry, and three uninstrumented cells per program and tier.
- Machine: one Apple M4 Pro laptop (aarch64, 14 cores, 48 GB, macOS).
- The protocol, the runner, the analysis and the control builder were sealed by hash before the first evaluation run (`results/freeze.json`).
- What was reproduced (C21): on the 5 development programs, the order of 7 monitors by execution-only overhead on Winch matched the order in the authors' released Wizard JIT data (Spearman 0.964, cache-sim most expensive, basic-blocks and branches cheapest), within a tolerance written before those runs. The authors' released means, re-scored here, already split by monitor class from Wizard's interpreter to its JIT (C22, released-output replay).

### Difference in setup from the paper

Section 5.2.4 of the paper (346:22), on the gap between Whamm and Pin for long-running programs, says: "A significant portion of the gap for long-running programs is the code quality of Wizard's SPC JIT when compiling complex monitor code. We expect that in another engine with a more optimizing compiler, monitor code speed will approach optimal." This study tested a version of that expectation in a different setup (C25):

- Compilers: Winch to Cranelift and Liftoff to TurboFan, compared inside each engine, where the paper measured Wizard's interpreter and single-pass JIT and compared Whamm with Pin.
- ISA: aarch64 instead of x86-64.
- Timing: execution only, without compilation, start-up or report flushing, where the paper timed whole processes.
- Endpoint: K for four inline monitors, where the paper's sentence concerns icount, imix and cache-sim against Pin.

Taking the minimal probe at the same addresses as "optimal", the literal expectation agrees with the control: on both optimizing tiers Whamm's per-site probes cost what the minimal probe costs (G 0.98 to 1.00). The global counters also agree in V8, where their cost share fell to 0.30 and 0.38. The prediction this study derived from the sentence, that an optimizing tier cuts every inline monitor's cost by more than the program's time, holds in neither engine:

- In V8 the per-site monitors' share of run time rose 2.12 and 2.24 times, and the diagnostic split shows TurboFan leaving their absolute overhead at 0.95 and 1.00 of Liftoff's while the programs ran 2.24 times as fast.
- In wasmtime imix rose (1.53), hotness is inconclusive, and the instr-coverage label did not hold in the clean rerun.
- cache-sim, the third monitor the sentence names, is descriptive here: 0.81 in wasmtime and 1.17 in V8.

The result partly runs against the authors' stated expectation. It is reported with the four differences in setup listed above, here and under methods and limits on the site, and never as the headline result.

### Limits

- One machine (C23). Every run, the clean rerun included, used one Apple M4 Pro laptop with the same pinned Node and Python binaries, so nothing here shows how K moves to another machine or to x86-64, where the paper measured. `environment/inputs.lock.json` pins Node 24.18.0 and Python 3.14.6 by absolute Homebrew path and sha256. Another machine either uses binaries with exactly those hashes, or writes a dated `AMENDMENT-<n>.md` first, with copies of the runner, lock and seal under new names and new run directories, and labels its timings exploratory (`environment/README.md`, section "Another machine").
- Program length. The programs are PolyBench/C medium, and some uninstrumented runs are well under a millisecond (jacobi-1d: 52 to 198 microseconds), so Tu is the least stable quantity in K. The robust-spread limit and the discordant-pair floor guard against it: jacobi-1d is out of the first run's cells, and the floor decided the two uncertain wasmtime labels.
- Execution only. Compilation and report flushing are outside every number, so no result here describes whole-process overhead as in the paper's Fig. 8.
- K is a share, not a speed. It compares each monitor's cost with the program's time on the same tier. The authored diagnostic splits it, but it cannot separate the probes' own memory traffic from optimizations of the program that the probes prevent.
- Where the state lives. In every hotness and instr-coverage module built here (29 of each, evaluation and development programs), the probes load and store records in memory 2, a memory Whamm adds to the program, while icount and imix update Wasm globals. The class contrast therefore cannot tell per-site records apart from accesses to a non-default memory, and no control here moves the records into memory 0 or into globals. Record layout is part of the per-site cost on the optimizing tiers (S2, C34).
- The minimal probe is the aarch64 sequence of a load, an add and a store. Footnote 9 of the paper describes x86-64, where an optimizing compiler could fold a counter update into one instruction, and that case is untested.
- Engine versions and flags are exactly those above. Winch is reached through the wasmtime C API strategy value 2, checked by disassembly (`results/preflight/engine-check.json`).
- Machine load. Other processes were not stopped. The 1-minute load average during the timing runs ran from 4.01 to 15.92 in the first run and from 4.05 to 15.22 in the rerun.
- Statistics. The 8 cells share programs and are Holm-adjusted. With 24 programs a tie could be shown with 80% power only in the V8 instr-coverage cell, so the inconclusive cells are not ties.
- Whamm's commit `f7ffe1b10f68` has no license file, so its binary, its modules, the control modules and the captured reports stay private. The published numbers come from them.

## What is unrun

- The paper's own experiments (the artifact's `./run.sh`, a Docker setup on x86-64 Linux with Wizard, V8 and Pin): not runnable here, because this machine is arm64 and Docker is not used.
- The wei engine target, Wizard-native monitors, Pin, and the mem-access monitor: outside this protocol.
- S4 (Pulley), S5 (the unlicensed handwritten Wirm monitors) and M2 on the evaluation programs: dropped from the protocol before the seal.
- Runs on another machine: unrun. The route is the "Another machine" section of `environment/README.md`, and then the Commands section of PROTOCOL.md.
- The emitter change that the M3 reading names (IDEAS.md, idea 4): not written, so no command exists yet.
- Separate validation of the two authored diagnostics (`scripts/diag_absolute_overhead.py`, `scripts/diag_ro_counts.py`): unrun.
- The final check of the release archive on a fresh extraction, the deployment of the site and the checks of the hosted copy: not done yet.
- The Kiro protocol panel that PROTOCOL.md lists as unrun: not run.

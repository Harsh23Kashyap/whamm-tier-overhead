# Discriminating-power check: plan and criteria

Written on 30 Nov 2026 before the power runs (`power-exec`, `power-pulley` in `scripts/dev_run.py`). Development slice only. Results go to `results/dev/discriminating-power.json` and the summary at the end of this file. Nothing here is evidence for or against the hypothesis; it decides whether the design can tell the outcomes apart at this scale before the protocol is sealed.

## Runs

- `power-exec`: the 5 primary monitors (icount, imix, hotness, basic-blocks, instr-coverage), `--no-report` modules, plus the uninstrumented program before and after them, on Winch, Cranelift, Liftoff and TurboFan, 5 programs, 1 warm-up and 10 timed runs per cell. All four tiers of one cell run back to back.
- `power-pulley`: the same 5 monitors on Pulley (wasmtime's interpreter, Cranelift's default optimization level) and Winch, for the 3 shortest dev programs (gesummv, trmm, syr2k), 1 warm-up and 3 timed runs per cell.

## Criteria

- P1, ordering from the paper. The paper's qualitative order of monitors at a baseline tier is reproduced. This is taken from the baseline (BASELINE_FIDELITY.md, criteria A1 to A3 on Winch), not from a new run.
- P2, precision of the tier contrast. For each engine pair (Winch to Cranelift, Liftoff to TurboFan), a two-level bootstrap on the dev slice (10,000 resamples, seed 20261130: programs with replacement, then the 5 runs inside each cell with replacement) gives the spread of log K. Projected to the 24-program cohort by the factor sqrt(5/24), the 95% half-width of log K must be at most log 1.10 = 0.0953 in both engines, the limit GAP.md sets for an inconclusive interval. Run-to-run spread is reported as the share of cells with a coefficient of variation of at most 5%, for single runs and for samples of 2 back-to-back runs, to set the repetition rule.
- P3, tier shift against the paper's own tier data (reported, does not block). In the released Wizard data for gesummv, trmm and syr2k, the execution-time overhead of icount and imix rises more from interpreter to JIT than that of hotness and basic-blocks. P3 asks whether Pulley to Winch gives the same class order.

The check passes when P1 and P2 hold. If P2 fails, the protocol raises the number of runs or back-to-back repetitions and the check is repeated on the dev slice before the seal. A P3 failure is recorded as a difference between Pulley and Wizard's interpreter.

## Summary

Added after the runs on 30 Nov 2026. `power-exec-2026-11-30` has 140 cells (none failed, 409.6 s) and `power-pulley-2026-11-30` has 42 (none failed, 53.5 s). The analysis is `discriminating-power.json`, from `python3 scripts/dev_analyze.py power results/dev/power-exec-2026-11-30 results/dev/power-pulley-2026-11-30 results/baseline/released-dev-slice.json results/dev/discriminating-power.json`. These are design data from the development slice, not evidence about the hypothesis.

- P1 passes. From the baseline: Spearman 0.964 on Winch and 0.893 on Liftoff against the released order, with A2 and A3 met on both.
- P2 fails in both engines. The projected 95% half-width of log K at 24 programs is 0.163 for Winch to Cranelift and 0.125 for Liftoff to TurboFan, against the limit of 0.0953. On the dev slice (5 programs, 24 of 25 program and monitor pairs in each engine), K is 0.648 [0.435, 0.895] for wasmtime and 0.820 [0.570, 0.961] for V8. Run-to-run spread is small: the median coefficient of variation of the first 5 timed runs is 0.33% to 0.60% on the four tiers. The width comes from differences between programs. In a post hoc split (`variance-decomposition.json`, exploratory), the program part of the spread of log K is 0.19 for wasmtime against 0.03 for the runs, so the remedy this plan named, more runs per cell, would not close the gap.
- P3 is not reproduced. Pulley to Winch raises icount's overhead most (shift 5.82), as Wizard's interpreter to JIT does (2.37). But hotness (2.83) shifts more than imix (1.57) here, while in the released data imix (1.93) sits above hotness (0.98). This is recorded as a difference between Pulley and Wizard's interpreter.

Decision: the check does not pass as stated. The baseline order holds, but the pooled K cannot resolve the tie band with 24 programs. The design has to change before the seal, and the check has to be repeated on the dev slice under the new design. What the dev data point to:

1. The pooled K hides opposite movements. In V8, K is 0.331 [0.224, 0.436] for the global counters and 1.568 [1.050, 1.748] for the per-site records. In wasmtime both classes sit near 0.65: 0.683 [0.446, 0.977] and 0.624 [0.414, 0.857]. The class effects are far from 1 (|log K| from 0.38 to 1.11), larger than their projected half-widths at 24 programs (0.117 to 0.181), so class-level directions can be told apart, while a tie within [0.91, 1.10] cannot be shown at any level with this cohort. The protocol needs class-level endpoints (M1) and an equivalence margin that 24 programs can resolve, or a statement that a tie is out of reach.
2. basic-blocks has relative overheads of 1.08 to 1.23 (geometric means per tier), so its k divides small differences. Its adi pair falls below the 1.05 floor under Winch and has RO at or below 1 under TurboFan. A higher floor, or a descriptive role for basic-blocks, would take much of the run noise out of the per-site class.
3. Taking the median of runs 6 to 10 instead of 1 to 5 lowers the run part for wasmtime (0.032 to 0.020) but not for V8. A few cells start slow: one Cranelift cell of uninstrumented syr2k ran 7.1 to 7.6 ms in its first timed runs and 6.4 to 6.5 ms later, an 11.5% shift of that cell's median against the earlier uninstrumented cell.

Static code size, gesummv (`m2-codesize-gesummv.json`, from `python3 scripts/m2_codesize.py gesummv private/scratch/correct-2026-11-30/winch results/dev/m2-codesize-gesummv.json`): machine instructions added per probe site.

| Monitor (sites) | Winch | Cranelift | Liftoff | TurboFan |
|---|---|---|---|---|
| icount (9,898) | 2.95 | 2.00 | 4.98 | 3.83 |
| imix (9,898) | 2.98 | 2.17 | 4.99 | 9.74 |
| hotness (9,898) | 16.63 | 6.35 | 6.95 | 10.45 |
| basic-blocks (1,287) | 16.49 | 4.21 | 6.99 | 7.10 |
| instr-coverage (9,898) | 10.42 | 2.85 | 4.35 | 5.96 |

These counts are whole-module differences, so whatever a compiler changes in the code around each probe enters them. TurboFan's uninstrumented module is also 5.4 times the size of Cranelift's (36,620 against 6,786 instructions). Winch adds about 16.5 instructions for each per-site counter increment (hotness, basic-blocks), 10.4 for each instr-coverage flag store and about 3 for each global counter increment.

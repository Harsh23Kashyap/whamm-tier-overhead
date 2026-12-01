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

Not yet run.

# Discriminating-power check, second design: plan and criteria

Written on 30 Nov 2026 before any of the runs below. Development slice only (gesummv, trmm, syr2k, adi, lu). The first check (PLAN.md) failed P2: the pooled K could not resolve the tie band [0.91, 1.10] at 24 programs. These runs test the revised design that PROTOCOL.md will fix. They are design data, not evidence for or against the hypothesis.

## What changed in the design

- Primary endpoint: K per engine and per primary monitor (icount, imix, hotness, instr-coverage), eight cells, Holm-adjusted, instead of one pooled K per engine.
- Tie margin: [0.80, 1.25] for K, tested by two one-sided bootstrap tests.
- Floor: a pair enters only if its relative overhead on the baseline tier is at least 1.25. basic-blocks (relative overheads 1.08 to 1.23 on the dev slice) becomes descriptive.
- Cells: 3 warm-up runs and 7 timed runs, the median of the 7 kept; a cell whose robust spread (1.4826 times the median absolute deviation over the median) exceeds 5% is measured once more. The uninstrumented program is timed three times per program and tier (first, middle, last).
- New modules: the footnote-9 control (`scripts/minprobe.py`, min mode) for hotness, instr-coverage and basic-blocks, and hotness with counters in 4-byte slots (dense mode).
- New correctness checks: final program memory of every instrumented and control module equal to the uninstrumented run's, the control's probe memory equal to Whamm's byte for byte, and the dense control's counters equal to Whamm's (`scripts/wt_memory.py`, `scripts/v8_memory.mjs`).

## Runs, in this order

```
python3 scripts/minprobe.py batch --cohort dev --log results/dev/controls-dev.json
python3 scripts/eval_run.py dev-correct results/dev/check2-correct-2026-11-30
python3 scripts/eval_run.py dev-memory results/dev/check2-memory-2026-11-30
python3 scripts/eval_run.py dev-time results/dev/check2-time-2026-11-30
python3 scripts/eval_analyze.py correct dev results/dev/check2-correct-2026-11-30 results/dev/check2-memory-2026-11-30 results/dev/check2-correct.json
python3 scripts/eval_analyze.py endpoints dev results/dev/check2-time-2026-11-30 results/dev/check2-correct.json results/dev/discriminating-power-2.json
```

The three runs go through `prt heavy`.

## Criteria

- Q1, pipeline. Every control module builds and passes the build checks in `controls-dev.json` (text round trip byte-identical, the same sites in the report and no-report module, no unmatched probe-memory access in a no-report module). Every cell of the three runs exits 0. `check2-correct.json` passes for all 5 programs: 45 monitor pairs, 15 control pairs and 5 dense controls.
- P1, ordering from the paper. Unchanged and already met (BASELINE_FIDELITY.md, A1 to A3 on Winch).
- P2r, precision. In each of the 8 primary cells, the projected 95% half-width of log K at 24 programs, t(0.975, 23) times SD over the square root of 24, with SD the standard deviation of program-level log k over the 5 dev programs, is at most log 1.25 = 0.223. An effect twice the margin (K at most 0.64 or at least 1.56) would then sit clear of 1.
- C1, cost. The cell seconds of the three runs, times 24/5, come to at most 4 hours.

## What follows from each result

- Q1 fails: the cause is fixed before the seal and the check is repeated in new run directories; the failed runs are kept.
- P2r fails in a cell: the cell stays primary, and PROTOCOL.md states that a tie is out of reach in that cell at 24 programs, so a result there that rejects neither test is inconclusive.
- C1 fails: the protocol cuts, in this order, the dense control (S2), then the contrast monitors to 3 timed runs, then the basic-blocks control.

# Exposure ledger

What any agent saw before the protocol seal. The evaluation cohort is the 24 PolyBench programs outside the development slice (gesummv, trmm, syr2k, adi, lu). Entries are appended; none is edited.

| Date | Stage | What was seen | Programs | Source |
|---|---|---|---|---|
| 30 Nov 2026 | 2 to 4 | Released whole-process means of both artifact CSVs (Wizard interpreter and JIT, Whamm and Wirm rewriting, Wasabi, base runs), their per-monitor geometric means over 29 programs, Whamm-over-Wirm gaps by third and report-flush shares | All 29 | `results/released-replay/replay-2026-11-30.json`, `results/released-replay/wasabi-tiers-2026-11-30.json` |
| 30 Nov 2026 | 5 | Released Wizard `main:time_us` metric and `calc-report` rows of `polybench-opts.csv`, restricted by the script to the development slice; spot checks printed rows for gesummv and trmm only | 5 dev programs | `scripts/released_dev_slice.py`, `results/baseline/released-dev-slice.json` |
| 30 Nov 2026 | 5 | Whamm instrumentation of the dev slice with all 10 monitor scripts, full and `--no-report` (100 modules); module imports, memories and globals listed for gesummv | 5 dev programs | `results/preflight/instrument-dev.json` |
| 30 Nov 2026 | 5 | Captured reports of 9 monitors on Winch, Cranelift, Liftoff and TurboFan, and of the 5 primary monitors on Pulley for gesummv, trmm and syr2k; their hashes, sizes and the cross-check of icount, hotness and imix totals | 5 dev programs | `results/preflight/correct-check.json`, `results/preflight/report-consistency-winch.json` |
| 30 Nov 2026 | 6 | Execution-only and whole-process relative overheads of 9 monitors on Winch and Liftoff, per program and per monitor, with run-to-run spread | 5 dev programs | `results/baseline/baseline-verdict.json` |
| 30 Nov 2026 | 7 | k and K for the 5 primary monitors on both engine pairs, per program and per class, with bootstrap intervals; Pulley-to-Winch shifts; static machine-code size per probe on gesummv; a post hoc split of the interval width | 5 dev programs (3 for Pulley, 1 for code size) | `results/dev/discriminating-power.json`, `results/dev/variance-decomposition.json`, `results/dev/m2-codesize-gesummv.json` |
| 30 Nov 2026 | 8 | Footnote-9 control and dense-layout modules and their build checks; reports, program output and final memories of 9 monitors and 4 control variants on 4 tiers; execution-only times of 13 module variants and the uninstrumented program on 4 tiers; k, K, G, L, relative overheads, compile times and projections to 24 programs | 5 dev programs | `results/dev/controls-dev.json`, `results/dev/check2-correct.json`, `results/dev/discriminating-power-2.json`, `results/dev/check2-verdict.json` |
| 30 Nov 2026 | 8 | A second Whamm instrumentation of one program with the 9 monitors, its module hashes against the stage-5 build, and the reports of the two builds of the imix and branches report modules on Winch | gesummv | `results/dev/whamm-determinism.json`, `results/dev/whamm-determinism-reports.json` |

No module of an evaluation-cohort program has been instrumented, compiled or run on this machine, and no released `main:time_us` value of an evaluation-cohort program has been computed.

## After the seal

The sentence above held when the protocol was sealed at 22:45 on 30 Nov 2026. The rows below record what was seen after the seal.

| Date | Stage | What was seen | Programs | Source |
|---|---|---|---|---|
| 30 Nov to 1 Dec 2026 | 9 | Whamm and control modules of the evaluation programs with their build logs and build checks; the instr-coverage report and no-report modules of symm, disassembled and rebuilt for AMENDMENT-1, and every no-report module rebuilt; correctness, memory and timing cells on 4 tiers; the sealed analysis outputs (correctness flags, k, K and labels, M1, M3, secondary and sensitivity results) | 24 eval programs | `results/extension/`, `AMENDMENT-1.md` |
| 1 Dec 2026 | 10 | The stage 9 summary in CONTINUATION.md, read before the validator was written; then the raw outputs of the three evaluation runs (plans, progress logs, cell files, receipts, captured reports and program output, memory dumps), both build logs, `correct.json` and `analysis.json`, all recomputed by the separate validator | 24 eval programs | `validate/validate_extension.py`, `results/extension-validation.json` |
| 1 Dec 2026 | 11 | The clean rerun's modules, build logs and build checks, its correctness, memory and timing cells and its analysis outputs, compared field by field with the first outputs; the first run's two symm instr-coverage report modules run again in the rerun environment | 24 eval programs | `results/rerun.json`, `results/rerun-1/`, `private/rerun-1/` |

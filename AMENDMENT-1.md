# Amendment 1: a failed control build check for symm with instr-coverage

Written on 30 Nov 2026 at 23:23 (+0530), after the evaluation modules were built and the correctness run had finished, and before the memory run, the timing run and any analysis. At that point only the build logs and the correctness run's summary (1,248 cells, 0 failed attempts) had been read. No timing cell of an evaluation program had run.

## What failed

`scripts/minprobe.py batch --cohort eval` built 336 of 336 control modules and exited 1, because 1 of its 72 build checks failed (`results/extension/controls-eval.json`, receipt `results/extension/receipts/controls-eval.json.gz`). For symm with instr-coverage, the rewrite found 10,176 flag sites in Whamm's no-report module and 10,173 in Whamm's report module, so `same_sites_in_both_modules` is false. The other 71 checks passed. Every text round trip without a rewrite was byte-identical, and no no-report module had an unmatched probe-memory access.

## Cause

Whamm put three fewer probes into the report module. The rewriter rewrote every site it found in both modules.

- The report module `private/out/whamm/instr-coverage/symm-report.wasm` (sha256 `29a3083751e234215048f8ec6df8ab9d30fe007178e3ee0b2cea2fea053b94aa`) holds 10,173 probe stores (`i32.store 2 offset=28 align=1`). The no-report module (sha256 `b7adf172eba6bb3cc999b2e8370d7fbd5e0890043228c15f2a2e361203b96978`) holds 10,176. The three missing sites are in two functions: function 21 has 685 against 687, and function 43 has 22 against 23.
- Four more builds of the report module into `private/scratch/stage9-diag/`, with the same binary, input files and flags, gave 10,176 sites each, and all four have the same sha256 (`2ab029ee793a301af36cd7baa69da05aa48cabe89a59af9ad18e5a2c9cd96d13`). A rebuild of the no-report module gave the evaluation build's sha256.

Whamm's report mode was therefore not deterministic for this pair: 1 of 5 builds dropped 3 of 10,176 sites. At stage 8, 2 of 9 report modules of gesummv also differed between builds, there only in constants of the report code (`results/dev/whamm-determinism.json`).

## What this changes

It changes nothing in the sealed runs or the sealed analysis.

- The timed module for this pair is the no-report module, with all 10,176 sites. The timed control is built from it (10,176 flags in `instr-coverage-min/symm-noreport.wasm`).
- Only the correctness run uses the report module. Its report must be the same on all four tiers and not empty, and the minimal-probe report module built from it must print the same report. Both sides of each check come from the same 10,173-site module, so the checks still test cross-tier agreement and the control. The report printed for symm with instr-coverage counts 3 fewer sites than the timed module executes.
- `scripts/eval_run.py` and `scripts/eval_analyze.py` do not read the build checks. No sealed file, input or module changes, and the runs use the run directories named in PROTOCOL.md (`eval-correct-1`, `eval-memory-1`, `eval-time-1`).
- The pair is not excluded. The protocol has no rule that removes a pair for a failed build check, and adding one after the seal would change the analysis. The sealed leave-one-out range of K already shows what dropping any one program does, symm included. The findings must state this discrepancy beside the instr-coverage cells and beside M3.

## Added diagnostic

`scripts/amend1_build_check.py` is new and not sealed. It writes `results/extension/amendment-1/build-check.json`, with its receipt and console log in the same folder. It checks:

1. All 216 no-report modules of the evaluation cohort, rebuilt into `private/scratch/amend1/whamm/` with the build log's own Whamm calls, against the sha256 in `results/extension/instrument-eval.json`.
2. The count of global-counter probes (`global.get N`, `i32.const 1`, `i32.add`, `global.set N`) per function in the report and no-report modules of icount and imix, over the functions both modules share (48 pairs). The build checks already make this comparison for the per-site monitors.

## Diagnostic result

Added at 23:27 on 30 Nov 2026, before the memory and timing runs started. The diagnostic was queued through `prt heavy` at 23:19, waited for another heavy job to release the shared lock, ran for 196.2 s (its receipt, `results/extension/amendment-1/receipts/build-check.json.gz`) and finished at 23:26.

- 216 of 216 rebuilt no-report modules have the sha256 of the evaluation build, so every Whamm module the timing run uses rebuilds to the same bytes. The control modules were not rebuilt.
- 48 of 48 icount and imix pairs have the same number of global-counter probes in the report and no-report module, function by function (icount: 7,422 to 10,773 sites per program).
- With the 71 per-site build checks that passed, symm with instr-coverage is the only report module known to differ from its no-report module in probe sites. The four secondary monitors whose probes use other instruction sequences (branches, cache-sim, call-graph, loop-tracer) were not checked this way.

## Labels and kept files

- The first outputs stay as they are: `controls-eval.json`, `controls-eval.log`, the receipt and every module.
- Anything computed under this amendment is labelled authored diagnostic and is not part of the primary result.

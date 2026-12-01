# scripts

This folder holds the study's code: instrumentation, timers, runners, the sealed analysis, the control builder and the checks written after the runs. Every script runs from the package folder and writes new files only; each one stops if its output already exists. Usage lines are in each file's docstring or header comment.

## Sealed with PROTOCOL.md

`results/freeze.json` holds the sha256 of these files. They have not changed since the seal, and any later change would need a dated `AMENDMENT-<n>.md` and new run directories.

- `protocol_common.py`: the cohort rule, constants, and the seal and input checks shared by the others.
- `instrument.py`: rewrites the PolyBench/C programs with the artifact's Whamm monitor scripts. With `--cohort eval` it refuses to start unless the seal and the locked inputs match.
- `minprobe.py`: rewrites Whamm's per-site probes into the minimal form of footnote 9 of the paper (same record address, memarg and sites, without the round trip through a local), and builds the dense-layout controls. Outputs must validate under the pinned wasm-tools.
- `eval_run.py`: runs one plan (correctness, memory or timing cells). Each cell is one process under a sandbox profile that denies network access and leaves a gzip receipt and a progress line. Evaluation plans start only if the seal, the locked inputs and every module's build-log sha256 match.
- `eval_analyze.py`: the analysis fixed by the protocol. `correct` writes `results/extension/correct.json`; `endpoints` writes `results/extension/analysis.json`.
- `wt_time.py` and `v8_time.mjs`: in-process timers for `_start` under one wasmtime or V8 tier.
- `wt_memory.py` and `v8_memory.mjs`: run `_start` once and hash every exported memory.
- `receipt.py`: runs one command and keeps a gzip receipt of it.

The sealed commands, in order, are in the Commands section of PROTOCOL.md.

## Before the seal

- `preflight_engines.py`: records that each named tier is the one that runs, by disassembly.
- `check_correct.py` and `report_consistency.py`: correctness checks on the development slice.
- `cli_time.py`: whole-process timing of `wasmtime run`, used for the baseline check against the paper's Fig. 8.
- `dev_run.py`, `dev_analyze.py`, `dev_check2.py`, `dev_determinism.py` and `dev_variance.py`: development-slice runs, the baseline verdict, the two pre-seal design checks, a repeat build of one program, and a post hoc look at interval width (exploratory).
- `m2_codesize.py`: machine instructions added per probe site on each tier (mechanism check M2, static form).
- `released_dev_slice.py`, `replay_released_csvs.py` and `replay_wasabi_tiers.py`: re-score the authors' released run times (released-output replay).

## After the runs

- `amend1_build_check.py`: the diagnostic behind `AMENDMENT-1.md` (rebuilds of the timed modules and probe counts of the report modules).
- `clean_rerun.py`: the clean rerun, `prepare <name>` then `run <name>`, in a fresh copy of the sealed files.
- `rerun_report_check.py`: authored diagnostic; runs the first run's report modules again in the rerun's environment.
- `diag_absolute_overhead.py`: authored diagnostic, exploratory and not separately validated. It splits each program's k into the program's own speedup and the change in the monitor's absolute overhead.
- `diag_ro_counts.py`: authored diagnostic; the number of programs behind each geometric-mean relative overhead in S1.
- `check_claim_evidence.py`: resolves every evidence pointer in `claims.json`, checks each display value against its claim's text and checks the rerun labels.

## What runs on the published files alone

The analysis, the two diagnostics and the claims check read only files in `results/`, so they run without Whamm or any unpublished input, and each output matches the stored one byte for byte:

```
python3 scripts/eval_analyze.py endpoints eval results/extension/eval-time-1 results/extension/correct.json /tmp/analysis.json
python3 scripts/diag_absolute_overhead.py results/extension/eval-time-1 results/extension/correct.json results/extension/analysis.json /tmp/absolute-overhead.json
python3 scripts/diag_ro_counts.py results/extension/eval-time-1 results/extension/correct.json results/extension/analysis.json /tmp/ro-counts.json
python3 scripts/check_claim_evidence.py
```

Expected sha256 of the three outputs: `e6533f459a1853a19376ae3d476464c21b4a39d966ca1c88e0cfedcb21196fbe` (analysis), `7e658417626810ed4e69661311e3804723924f1d50480d43b14a3a77c01a5d41` and `5d089316e59ab2ebb8322c576b9988ad368d09356e543ebd6639d57b97d213d4` (the diagnostics). The claims check prints `35 claims, 0 problems`.

The correctness summary, `python3 scripts/eval_analyze.py correct eval results/extension/eval-correct-1 results/extension/eval-memory-1 <out.json>`, also reads the probe-memory dumps of the memory run for the dense-layout check. Those dumps come from Whamm-built modules and are not published, so without them it reports 0 of 24 dense controls and exits 1; next to them it reproduces `results/extension/correct.json` (sha256 `f9828ad877c4a80f16ed146d03c4e816571ec953a62f5190c92b1f8fe6d8390f`).

Instrumentation, the control builder, the runners and the clean rerun need Whamm at commit `f7ffe1b10f68` and the artifact's binaries (`environment/README.md`). That commit has no licence file, so no Whamm binary or module built from it is published.

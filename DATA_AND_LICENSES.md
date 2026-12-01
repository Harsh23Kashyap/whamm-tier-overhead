# Data and licences

What the study read, what it produced, under which terms, and what this repository leaves out. Hashes and retrieval dates are in `SOURCES.md`, `READ_COVERAGE.json` and `environment/inputs.lock.json`.

## Inputs

| Input | Source | Licence | In this repository |
|---|---|---|---|
| The paper: Gilbert et al., "Debugging WebAssembly? Put Some Whamm on It!", PACMPL 9 (OOPSLA2), Article 346, 2025 | https://doi.org/10.1145/3763124 | CC BY 4.0 | No copy. `FINDINGS.md` quotes two sentences of Section 5.2.4 with attribution; no figure is reproduced or redrawn. |
| 29 PolyBench/C programs compiled to WebAssembly, with `sorted.txt`, the program order that fixes the evaluation cohort | The paper's artifact, https://github.com/ejrgilbert/oopsla2025-whamm-artifact, commit `e393f5eb6d8292f9291b650c6c8094c987f09eda` | PolyBench/C: the Ohio State University distribution terms (redistribution keeps the notice; no endorsement; an indemnity clause). The artifact: Apache-2.0 | No copy. Each file is named with its sha256 in `environment/inputs.lock.json`, and `environment/fetch_artifact.sh` fetches it from the artifact. |
| Whamm monitor scripts (icount, imix, hotness, instr-coverage, basic-blocks, branches, cache-sim, call-graph, loop-tracer) and three runtime libraries | The same artifact commit | Apache-2.0 | No copy; named and hashed as above. |
| The authors' released run-time means, `polybench-fmks.csv` and `polybench-opts.csv` | The same artifact commit | Apache-2.0 | No copy. The values re-scored from them are in `results/released-replay/` and `results/baseline/`. |
| Whamm, the instrumentation tool | https://github.com/ejrgilbert/whamm, commit `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b`, the artifact's pin | No licence file at that commit (Apache-2.0 was added to the repository later, in commit `513604501f07`) | No binary, no source and no module built by it. |

No input describes people. The study has no participants, collects no personal data and measured no live system; every timing, correctness and memory run was sandboxed with network access denied.

## Outputs of this study

`results/` holds the first outputs of this study's runs: timing cells with their timed runs, correctness and memory hashes, build logs, gzip receipts of each command, the analysis, the validation records, the clean rerun's summaries and the diagnostics. They are released with the code under the MIT License in `LICENSE`. Values re-scored from the authors' released CSVs keep their attribution to the Apache-2.0 artifact.

`website/dist/data.json`, the site's data, is projected from those results by `website/build/project_data.py`, which checks the validation record and its hashes before writing.

## Left out of this repository

- Every module Whamm built (Whamm-instrumented programs, report and no-report variants), every control module derived from them, the reports they printed and the memory dumps of their runs. The Whamm commit used has no licence file. The published numbers come from these files, and their sha256 values are recorded in the build logs and run cells under `results/`.
- Raw run records and logs that contain absolute local file-system paths, most of them from the preflight, baseline and development-slice runs of 30 Nov 2026, made before the scripts switched to relative paths. Their summaries, the evaluation runs and the validation records are published.
- The paper's PDF, its supplementary material and every source clone.

# Sources

Checked on 30 Nov 2026. Every file listed with a hash was downloaded or cloned on that date; hashes are sha256 unless marked md5. Paper PDFs, the supplement and every clone stay under `private/` and are never published.

## The paper

| Source | Version and hash | License | Used for |
|---|---|---|---|
| E. Gilbert, M. Schneider, Z. An, S. Thalanki, W. Bowman, A. Y. Bai, B. L. Titzer, H. Miller. "Debugging WebAssembly? Put Some Whamm on It!" PACMPL 9 (OOPSLA2), Article 346, 2025. https://doi.org/10.1145/3763124 | Final version as distributed by NSF PAR, https://par.nsf.gov/servlets/purl/10666141 (record page https://par.nsf.gov/biblio/10666141). The PDF is the ACM DL file stamped "PDF Download 17 February 2026" plus the ACM cover page: 30 PDF pages (29 paper pages). sha256 `ab3c31372f7966c12fd921f18df2b6b78324dd648538f16593afeecaeab1b81b` | CC BY 4.0 (stated on the paper's first page) | Primary reading, all 30 pages |
| Supplementary material, cited as [20] in the paper | 6 pages, linked from the ACM DL record and served at https://files.atypon.com/acm/51a671b1254e19b59fd713f0d97e9daf. sha256 `d6922cf34eb5b6867015209227bf4ca9bf71214f58e32adb3bb7588bb37309b3` | ACM copyright notice with personal and classroom use permission; kept private and cited only | Full DSL grammar, Table 1 of uninstrumented run times (Wizard interpreter, Wizard JIT, V8, wasm2c machine code), artifact steps |
| arXiv preprint 2504.20192v1 (28 Apr 2025) | PDF sha256 `32cfa6e2922b1b6911fa5113be70a66a048e2ac2ec00fd51835cddbfaa8e1ebf`; source tarball from https://arxiv.org/e-print/2504.20192v1, sha256 `cdb8420f77007c7b9b0a24ae46ecb3415ef1af628b5327eed3321690f0002715`, 49 files unpacked in `private/papers/arxiv-2504.20192v1-src/` | CC BY 4.0 (arXiv record) | Version comparison only; arXiv has no later version, so the final paper is the reference |

The ACM DL record page itself returned HTTP 403 behind a browser challenge, so the supplement was fetched from the file host the record links to.

## Artifact and code

| Source | Version | License | Used for |
|---|---|---|---|
| Artifact repository https://github.com/ejrgilbert/oopsla2025-whamm-artifact | Commit `e393f5eb6d8292f9291b650c6c8094c987f09eda` (5 Jan 2026). Blobless sparse checkout of 167 paths in `private/src-clone/artifact/`: README, LICENSE, run and entrypoint scripts, `docker/`, `src/`, Whamm, Wasabi and Wizard-native monitors, the 29 PolyBench/C binaries with `sorted.txt` and `longer.txt`, and the two result CSVs. The V8, Pin, hyperfine and Wizard binaries and the Wasm-R3 suites were not fetched | Apache-2.0 (LICENSE file) | Evaluation scripts, monitor scripts, inputs, released results |
| Released results in the artifact | `resources/orig-results/polybench-fmks.csv` sha256 `49e9bbc086ebe62b5c0748fedbfd3abac25fac87ebb43772da88ecb9ee152b4e` (8,526 rows); `polybench-opts.csv` sha256 `4bb360dbbc8cc54582b0b577d2a87dae5be5c91218dfa163aecdf8ab017ee7c6` (7,627 rows) | Apache-2.0 | Released-output replay |
| Zenodo deposits of the artifact, concept DOI 10.5281/zenodo.16929455 | Version cited in the paper: 10.5281/zenodo.16929456 (22 Aug 2025), one zip of 7,628,535,911 bytes, md5 `92066fb6347605e555ab00ac5aeda91f`. Later version: 10.5281/zenodo.18157913, one zip of 483,169,840 bytes, md5 `bf2e0313d6bac734b6beda1bad91c91e`. Only the central directory of the later zip was read, by HTTP range requests (28,162 entries); neither zip was downloaded | Apache-2.0 (record metadata) | Checking what the deposit contains: its `resources/bin/whamm/` and `resources/bin/rewriting-instrumenter/` folders are empty, so the Whamm source is not part of the Apache-2.0 deposit |
| Whamm https://github.com/ejrgilbert/whamm | Artifact pin `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b` (19 Jul 2025), full clone in `private/src-clone/whamm/`. Also read: `2710be78cbc093e4705563d35bb10af4120bd0a9` (19 Nov 2026, version 2.0.1 line) | No LICENSE file and no license field at `f7ffe1b10f68`; Apache-2.0 LICENSE added on 17 Nov 2026 in commit `513604501f07`, present at `2710be78cbc0`; crates.io whamm 2.0.1 declares Apache-2.0 | The rewriting code path through EOF (READ_COVERAGE.json); drift between the two commits |
| Handwritten Wirm monitors https://github.com/ejrgilbert/rewriting-instrumenter | `2f23d7b261ec0b79809dcc57224ef06f40e8a5e2` (5 Aug 2025), the artifact's submodule pin, cloned to `private/src-clone/rewriting-instrumenter-PRIVATE-UNLICENSED/` | No license file anywhere in the tree. Read privately; nothing copied or published | Semantics and probe code of the paper's handwritten comparator |
| Wizard fork used by the artifact https://github.com/ejrgilbert/wizard-engine | `e4a786735d11e156f2fe32b8ad19a2e0da6fde43` (19 Jul 2025). Sparse checkout of `src/LICENSE` and `src/engine/compiler/SinglePassCompiler.v3` | Apache-2.0 (`src/LICENSE`) | Context only: how the paper's baseline JIT handles locals, globals and memories above index 0 |
| PolyBench/C binaries (29 `.wasm` files) and Whamm runtime libraries in the artifact | Per-file sha256 values are in READ_COVERAGE.json under `inputs_sha256` | PolyBench/C: Ohio State University distribution terms (notice kept, no endorsement, indemnity on the user), checked at Stage 2. Libraries: built from the Apache-2.0 artifact and Whamm sources | Inputs for later stages; module structure checked with a small section parser (imports, exports, memories) |

## Scripts and outputs written at this stage

| File | sha256 | What it is |
|---|---|---|
| `scripts/replay_released_csvs.py` | `692d84ed47be34e3717e3cfbb4b372055655f7e9f9dcfbe8879e9e4d78eddc05` | Checks both CSV hashes, then computes per-monitor geometric-mean relative overhead, the Whamm-over-Wirm absolute-overhead ratio per third, and the report-flush share |
| `results/released-replay/replay-2026-11-30.json` | `316e447387000cc86ca293bb083977a48324d05e11307ce23f1441a9e5d2f90a` | Its output; released-output replay; command `python3 scripts/replay_released_csvs.py private/src-clone/artifact/resources/orig-results results/released-replay/replay-2026-11-30.json`, exit 0 |
| `scripts/replay_wasabi_tiers.py` | `bc204554ef616fddd622619c8f3ba2882341e407ff567950666f5366f543e2df` | Instrumented Wasabi time under default V8 over `--liftoff-only`, per monitor |
| `results/released-replay/wasabi-tiers-2026-11-30.json` | `4c7323f76bbd0f93183f4961ab6524fec1dd5d1250fc8354338a95d69073a5d0` | Its output; released-output replay; command `python3 scripts/replay_wasabi_tiers.py private/src-clone/artifact/resources/orig-results results/released-replay/wasabi-tiers-2026-11-30.json`, exit 0 |

Both scripts write with exclusive file mode and refuse to overwrite an existing output.

## Engine and tool facts

| Source | Version | Used for |
|---|---|---|
| Wasmtime stability tiers page https://docs.wasmtime.dev/stability-tiers.html | Retrieved 30 Nov 2026 | aarch64-apple-darwin is a Tier 2 target; Winch on aarch64 lists multi-memory as supported and "complete for Core Wasm"; Pulley bytecode is emitted by Cranelift, not Winch |
| Local Node.js | 24.18.0, V8 13.6.233.17-node.50, from `node --version` and `node -p process.versions.v8` | Flags present: `--liftoff-only`, `--liftoff`, `--wasm-tier-up`, `--wasm-dynamic-tiering`, `--wasm-lazy-compilation`, `--wasm-inlining`, `--print-wasm-code`. The paper used V8 13.6.0, the same 13.6 line |
| Wasmtime RFC "wasmtime-baseline-compilation" https://github.com/bytecodealliance/rfcs/blob/main/accepted/wasmtime-baseline-compilation.md | Accepted RFC text | States approximate measurements: baseline compilation 15 to 20 times faster, code 1.1 to 1.5 times slower than Cranelift on a Sightglass subset |
| Whamm book, "Injection Strategies" https://ejrgilbert.github.io/whamm/intro/injection_strategies.html | Retrieved 30 Nov 2026 | Read in full for the novelty check; no performance or tier data |

## Literature for the gap and novelty checks

Searched on 30 Nov 2026 with the Semantic Scholar Graph API (citations of DOI 10.1145/3763124 and 10.1145/3620666.3651338), the OpenAlex API (works citing W4414978540), Exa web search and the GitHub issue search API for the Whamm repository. The searches and their results are listed in IDEAS.md. The last column says how much of each work was read; "snippet" means only the text a search engine returned.

| Work | Link and local copy | Used for | How it was read |
|---|---|---|---|
| Titzer et al., Flexible Non-intrusive Dynamic Instrumentation for WebAssembly, ASPLOS 2024 | https://doi.org/10.1145/3620666.3651338, https://arxiv.org/abs/2403.07973; `private/papers/arxiv-2403.07973v1.pdf`, sha256 `5e2c7fc793d6194f034c096a18f5bdb83aac50b78fc4bcfa10a0986c628bb2ad` | Interpreter against JIT overhead in Wizard | Section 5.4 read in the extracted text |
| Titzer, Whose Baseline Compiler is it Anyway?, CGO 2024 | https://arxiv.org/abs/2305.13241; `private/papers/arxiv-2305.13241v2.pdf`, sha256 `b668d5682d8236ba90f4f6c35737558e76ad36f504a0235031d35ced95938aaf` | Baseline compiler features (Fig. 3) | Fig. 3 and the paragraphs on constant tracking read |
| Gilbert, Fallin, Miller, Titzer, Write Once, Instrument Anywhere (Splicer), arXiv 2610.38682 (Oct 2026) | https://arxiv.org/abs/2610.38682; `private/papers/arxiv-2610.38682v1.pdf`, sha256 `3938f638f334fb3af76d1b3b3b7298a29e5f4a12e459cc2cc4f65c70c673d2d2` | Authors' later work | Keyword search of the extracted text, and the setup passage |
| Carissimi, Titzer, Wasure, arXiv 2602.05488 (Feb 2026) | https://arxiv.org/abs/2602.05488; `private/papers/arxiv-2602.05488v1.pdf`, sha256 `53c8155bac9cadd8c5ac3688a9b3ada065c1b486926041920884a3e5e054ca28` | Citing work by a co-author | Keyword search of the extracted text |
| Kocourek, Křikava, Donat-Bouillud, Vitek, MPLR 2026 paper on copy-and-patch JIT compilation for low-overhead dynamic program analysis | https://doi.org/10.1145/3828170.3828176 | Citing work | Abstract and evaluation snippets from the ACM DL page |
| Zhang, Liu, Yang, Cao, Li, Mystra: Declarative Dynamic Taint Analysis via Shadow Virtual Machine, arXiv 2607.12308 | https://arxiv.org/abs/2607.12308 | Citing work | Abstract snippet |
| Xu, Ma, Cao, Optimizing Type Duplication in WebAssembly Module Splitting, APSEC 2025 | https://doi.org/10.1109/APSEC66846.2025.00062 | Citing work (Semantic Scholar only) | Title and venue only |
| Munsters, Scull Pupo, Gonzalez Boix, Wastrumentation, ECOOP 2025, and its appendix (VUB technical report) | https://drops.dagstuhl.de/storage/00lipics/lipics-vol333-ecoop2025/LIPIcs.ECOOP.2025.23/LIPIcs.ECOOP.2025.23.pdf, https://soft.vub.ac.be/Publications/2025/vub-tr-soft-25-03.pdf; `private/papers/wastrumentation-ecoop25.pdf` (29 pages), sha256 `173844308c9ecd10febe59025ce6e18814900dcb2a26518c090659ca63263c28`; `private/papers/wastrumentation-appendix-vub-tr-soft-25-03.pdf` (3 pages), sha256 `a94c1518dac7f9ad2b68484f8e9704746fcae68122aa8dfb000252aa15b103bc` | Cross-engine overhead of woven analyses | Setup (Section 4.1), Node setup (4.5.2), cross-engine passage (4.5.4) and appendix D read |
| Lehmann, Pradel, Wasabi, ASPLOS 2019 | https://doi.org/10.1145/3297858.3304068 | Evaluation engine and tier | Setup snippet (Firefox 63.0a1 nightly) |
| Nakata, Matsubara, Poster: Feasibility of Runtime-Neutral Wasm Instrumentation for Edge-Cloud Workload Handover, SEC 2024 | https://doi.org/10.1109/SEC62691.2024.00068 | Citing work of the ASPLOS 2024 paper | Title only |
| Zaeske, Önem, Durak, Non-intrusive Coverage Measurement on Applications Compiled to WebAssembly, DASC 2026 | https://doi.org/10.1109/DASC70579.2026.11788040 | Citing work of the ASPLOS 2024 paper | Title only; a search found no full text |
| Machkasova, Arhelger, Trinciante, The observer effect of profiling on dynamic Java optimizations, OOPSLA 2009 companion | https://doi.org/10.1145/1639950.1640000 | Instrumentation changing JIT optimizations | Title and record snippet |
| Zheng, Bulej, Binder, Accurate profiling in the presence of dynamic compilation, OOPSLA 2015 | https://doi.org/10.1145/2814270.2814281 | Same | Abstract snippet; cited by the Whamm paper as [62] |
| Basso, Prokopec, Rosà, Binder, Optimization-Aware Compiler-Level Event Profiling, TOPLAS 2023 | https://doi.org/10.1145/3591473 | Same | Abstract snippet and the Whamm paper's description (346:24), [6] |
| Burchell, Larose, Marr, Towards Realistic Results for Instrumentation-Based Profilers for JIT-Compiled Systems, MPLR 2024 | https://doi.org/10.1145/3679007.3685058 | Same | Cited by the Whamm paper as [15]; not read |
| Near One, Replacing NEAR's Contract VM with Wasmtime (1 Jul 2026) | https://blog.nearone.org/research/2026/07/01/replacing-nears-contract-vm-with-wasmtime.html | Injected metering and Cranelift against Winch compile cost | Read in full |
| paritytech/wasm-instrument PR #34, gas metering with a mutable global | https://github.com/paritytech/wasm-instrument/pull/34 | Injected counter design | PR metadata snippet |
| wasmi-labs/wasmi issue #1088, stable fuel metering | https://github.com/wasmi-labs/wasmi/issues/1088 | Where wasmi meters fuel | Issue text snippet |
| Wasmtime issue #4109, slacked fuel metering | https://github.com/bytecodealliance/wasmtime/issues/4109 | Engine-level counter cost in Cranelift | Comment snippet with the fuel overhead figures |

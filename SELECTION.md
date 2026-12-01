# Paper selection

Stage 2 (paper choice), checked 30 Nov 2026. The candidates are 11 papers from 2023 to 2026 with Ben L. Titzer (Carnegie Mellon University) as an author.

## Method

- Authorship: checked on each paper's first page (his name with Carnegie Mellon University, and on most papers his CMU address) and, for the 8 papers with a venue DOI, on the Crossref record. The co-author lists agree in every case.
- Licenses: read from the LICENSE file in each repository, at the commit listed where one is given and otherwise at the default branch on 30 Nov 2026, not from the GitHub sidebar. "No license" means private use only; anything public must reimplement the mechanism.
- Artifacts: Zenodo record metadata, and the file lists of the larger archives, read without downloading them in full.
- No paper was named or offered by Titzer. The ASPLOS 2024 instrumentation paper was the paper of prior interest, so it was considered first.

## This machine

Apple M4 Pro (10 performance and 4 efficiency cores), 48 GiB RAM, macOS 26.7.3 on arm64, 27 GiB free disk. Free tools only, no Docker, CPU only, about 4 hours at most for a primary run.

Installed: Rust 1.97.1 (host target only), Node 24.18.0, OpenJDK 25 for arm64, Python 3.14.6, uv 0.11.31, Rosetta 2. Not installed: wasmtime, wasm-tools, wasi-sdk, Emscripten, Go, OCaml's opam.

One fact decides several gates. Wizard, the research engine most of these papers use, has its fast interpreter and its baseline JIT only on x86-64 Linux. Its `build.sh` (wizard-engine commit 1fd1e3e6e4a3) compiles the x86-64-darwin, arm64-linux and JVM targets with the portable interpreter alone. On this Mac Wizard runs only that interpreter, through the JVM build or the x86-64-darwin build under Rosetta 2. The Wizard README describes the fast interpreter as "nearly 40x faster than the simple interpreter". Any result that depends on Wizard's JIT or fast interpreter cannot be measured here.

## Candidates

| # | Paper | Venue, year | Titzer's position | Code license (file checked) | Gate |
|---|---|---|---|---|---|
| 1 | Flexible Non-intrusive Dynamic Instrumentation for WebAssembly | ASPLOS 2024 | 1 of 6 | Apache-2.0 (Wizard) | partial |
| 2 | Debugging WebAssembly? Put Some Whamm on It! | OOPSLA 2025 | 7 of 8 | Apache-2.0 | pass for the rewriting target |
| 3 | Write Once, Instrument Anywhere (Splicer) | arXiv preprint, 2026 | 4 of 4 | Apache-2.0 | partial |
| 4 | Wasm-R3: Record-Reduce-Replay for Realistic and Standalone WebAssembly Benchmarks | OOPSLA 2024 | 5 of 7 | MIT | fail (benchmark license) |
| 5 | Execution-Aware Program Reduction for WebAssembly via Record and Replay (RR-Reduce) | ASE 2025 | 3 of 5 | none | fail |
| 6 | Wasure: A Modular Toolkit for Comprehensive WebAssembly Benchmarking | arXiv preprint, 2026 | 2 of 2 | GPL-3.0 | pass |
| 7 | Whose Baseline Compiler is it Anyway? | CGO 2024 | 1 of 1 | Apache-2.0 (Wizard) | partial |
| 8 | RTBAS: Defending LLM Agents Against Prompt Injection and Privacy Leakage | arXiv preprint, 2025 | 5 of 7 | no code found | fail |
| 9 | Empowering WebAssembly with Thin Kernel Interfaces | EuroSys 2025 | 3 of 4 | MIT | fail |
| 10 | Unveiling Heisenbugs with Diversified Execution | OOPSLA 2025 | 4 of 5 | none (processing code) | re-analysis only |
| 11 | Unboxing Virgil ADTs for Fun and Profit | JENSFEST 2024 workshop | 2 of 2 | Apache-2.0 (Virgil) | pass, nothing to reproduce |

## Candidate details

### 1. Flexible Non-intrusive Dynamic Instrumentation for WebAssembly

- Venue: 29th ACM ASPLOS, published 27 Apr 2024, DOI 10.1145/3620666.3651338 (CC BY 4.0 per Crossref).
- Authors: Ben L. Titzer, Elizabeth Gilbert, Bradley Wei Jie Teo, Yash Anand, Kazuyuki Takayama, Heather Miller. Titzer is 1 of 6; all six are listed at Carnegie Mellon University.
- Open access: https://arxiv.org/abs/2403.07973 (v1, 19 pages).
- Code: https://github.com/titzer/wizard-engine, Apache-2.0. The license text is at `src/LICENSE` (commit 1fd1e3e6e4a3, 23 Nov 2026). The README links to a root LICENSE file that does not exist; source headers say "See LICENSE for details of Apache 2.0 license."
- Artifact: Zenodo 10.5281/zenodo.10871172, Apache-2.0, `experiments.zip` of 45.6 MB with result CSVs, plotting scripts and x86-64 Linux Wizard builds.
- Data and benchmarks: PolyBench/C (Ohio State University distribution license: redistribution with the notice kept, no endorsement, and an indemnity clause on the user), Ostrich (MIT), libsodium benchmarks (ISC).
- Gate: authorship pass, access pass, artifact pass, data pass, compute fit partial, scale fail for the main claims. Section 5 measures Wizard's interpreter and its JIT with and without intrinsification against DynamoRIO, Wasabi and bytecode rewriting, all on x86-64 Linux builds. Here the JIT results cannot be tested at all. The local versus global probe comparison (branch monitor: 1.0 to 2.2x with local probes, 7.7 to 16.4x with global probes) can be rerun in the portable interpreter, but a slower base interpreter shrinks overhead ratios, so the reported magnitudes are not a fair target. Result: survives only for interpreter-level and functional checks.

### 2. Debugging WebAssembly? Put Some Whamm on It!

- Venue: Proceedings of the ACM on Programming Languages 9 (OOPSLA2), Article 346, published 9 Oct 2025, DOI 10.1145/3763124.
- Authors: Elizabeth Gilbert, Matthew Schneider, Zixi An, Suhas Thalanki, Wavid Bowman, Alexander Y. Bai, Ben L. Titzer, Heather Miller. Titzer is 7 of 8, listed at Carnegie Mellon University in both versions.
- Open access: final version at https://par.nsf.gov/servlets/purl/10666141 (NSF public access copy); preprint at https://arxiv.org/abs/2504.20192 (v1, Apr 2025). The two differ: the final names the handwritten-rewriting library Wirm, adds monitors and reports PolyBench/C in short, medium and long sub-suites. The final version is the one to read.
- Code: https://github.com/ejrgilbert/whamm, Apache-2.0 (LICENSE at commit 2710be78cbc0, 19 Nov 2026; the crates.io package whamm 2.0.1 also declares Apache-2.0).
- Artifact: Zenodo 10.5281/zenodo.18157913, Apache-2.0, 483.2 MB, mirrored at https://github.com/ejrgilbert/oopsla2025-whamm-artifact (Apache-2.0). It holds the 29 PolyBench/C binaries, the Whamm monitor scripts, handwritten monitor modules for the engine target, and the original results as two CSV files of per-configuration mean run times (8,526 and 7,627 rows). Its README says the full artifact "will only work on an x86_64 Linux machine" because of Pin, that it runs in Docker, and that a full run "takes over a week".
- Data and benchmarks: PolyBench/C with the medium dataset (OSU license as in candidate 1). The artifact also carries Wasm-R3-Bench programs; those have no license (candidate 4) and are excluded.
- Comparators: Wirm (Apache-2.0). The handwritten Wirm monitors in https://github.com/ejrgilbert/rewriting-instrumenter, at the commit the artifact pins (2f23d7b261ec), have no license file, so they can run only privately or be reimplemented on Wirm. Wasabi is MIT.
- Gate: authorship pass, access pass, artifact pass, data pass, compute fit partial pass, scale pass for the rewriting comparison. The paper says its "bytecode-rewriting target can run instrumented programs everywhere", so Whamm-rewritten PolyBench modules should run natively here on wasmtime (Cranelift, Winch and the Pulley interpreter) and on V8 in Node 24 (`--liftoff-only`, or with TurboFan). This is expected from the tools' documentation and has not been run yet. The engine-interface results (trampoline and JIT inlining in Wizard, Sections 5.2.2 and 5.2.3) and the Pin comparison (Section 5.2.4) need x86-64 Linux and are out of scope. The released CSVs allow an exact re-scoring of the reported comparisons. Relative overhead (instrumented time over uninstrumented time) is a ratio, so it should carry over to another machine; the short, medium and long sub-suite boundaries may move, because run times on this CPU will differ from those on the paper's two Xeon Platinum 8168 processors.

### 3. Write Once, Instrument Anywhere: Portable, Sandboxed Tooling with WebAssembly Components

- Venue: arXiv preprint 2610.38682, v1 posted 28 Oct 2026. No venue yet.
- Authors: Elizabeth Gilbert (Carnegie Mellon University), Chris Fallin (F5), Heather Miller (Carnegie Mellon University), Ben L. Titzer (Carnegie Mellon University). Titzer is 4 of 4.
- Open access: https://arxiv.org/abs/2610.38682.
- Code: https://github.com/ejrgilbert/splicer, Apache-2.0 (LICENSE at commit 4fcf2408a300, 17 Nov 2026; crates.io splicer 2.4.1 declares Apache-2.0).
- Data and benchmarks: DeathStarBench Hotel Reservation (Apache-2.0) for the system comparison. The latency microbenchmarks are the authors' own, and their harness is not in the repository (no bench or eval files among the 258 tracked files).
- Gate: authorship pass, access pass, artifact partial (the tool is released, the evaluation harness is not), data pass, compute fit partial, scale partial. The per-call overhead measurements by interface type, middleware tier and payload size (Figures 7 and 8) can be rebuilt on wasmtime here. The comparison against an Envoy sidecar, an eBPF agent and in-language middleware (Figure 9) ran in Docker on a Xeon server and cannot run here.

### 4. Wasm-R3: Record-Reduce-Replay for Realistic and Standalone WebAssembly Benchmarks

- Venue: Proceedings of the ACM on Programming Languages 8 (OOPSLA2), published 8 Oct 2024, DOI 10.1145/3689787 (CC BY 4.0).
- Authors: Doehyun Baek (KAIST), Jakob Getz (University of Stuttgart), Yusung Sim (KAIST), Daniel Lehmann (Google), Ben L. Titzer (Carnegie Mellon University), Sukyoung Ryu (KAIST), Michael Pradel (University of Stuttgart). Titzer is 5 of 7.
- Open access: https://arxiv.org/abs/2409.00708.
- Code: https://github.com/sola-st/wasm-r3, MIT (LICENSE at commit 526cbd368427, 1 Jul 2026); Zenodo 10.5281/zenodo.13382344 (v0.1.0 snapshot, CC BY 4.0, 64.0 MB).
- Data and benchmarks: Wasm-R3-Bench lives in https://github.com/doehyunbaek/wasm-benchmarks, which has no license file. Its programs are binaries taken from third-party web applications, and nothing found grants a license to redistribute them.
- Gate: authorship pass, access pass, artifact partial (the README recommends building in a VS Code Dev Container, which runs on Docker), data fail, compute fit partial (recording drives live web applications in a browser; replay modules run on any engine). Result: fail for a public package.

### 5. Execution-Aware Program Reduction for WebAssembly via Record and Replay

- Venue: 40th IEEE/ACM ASE, 2025, DOI 10.1109/ASE63991.2025.00073.
- Authors: Doehyun Baek, Daniel Lehmann, Ben L. Titzer, Sukyoung Ryu, Michael Pradel. Titzer is 3 of 5 (Carnegie Mellon University).
- Open access: https://arxiv.org/abs/2506.07834 (v2).
- Code: https://github.com/sola-st/rr-reduce, no license file anywhere in the tree at commit 37d868098df2 (4 Sep 2026), and none declared in `package.json`.
- Data and benchmarks: wasm-reduction-bench in the same unlicensed benchmark repository as candidate 4; logs on Zenodo 10.5281/zenodo.17085390 (CC BY 4.0, 15.5 GB).
- Gate: authorship pass, access pass, artifact fail (no license), data fail (unlicensed bug programs; the logs exceed the disk budget), compute fit fail. The paper reports a mean of 14.5 minutes per program for RR-Reduce over 28 programs (about 6.8 hours in total) and 3.5 hours per program for Hybrid-Reduce. Each bug is tied to a specific build of one of three engines (the paper cites Wizard, WAMR and WasmEdge commits), and whether each trigger reproduces on arm64 is unknown. Result: fail.

### 6. Wasure: A Modular Toolkit for Comprehensive WebAssembly Benchmarking

- Venue: arXiv preprint 2602.05488, v1 posted 5 Feb 2026. Venue not confirmed.
- Authors: Riccardo Carissimi (Università degli Studi di Milano), Ben L. Titzer (Carnegie Mellon University). Titzer is 2 of 2.
- Open access: https://arxiv.org/abs/2602.05488.
- Code: https://github.com/r-carissimi/wasure, GPL-3.0 (LICENSE at commit b3485bf4a372, 10 Sep 2026). PyPI wasure 0.9 is a pure-Python wheel, GPL v3, classified for macOS and Linux.
- Data and benchmarks: bundled benchmark groups (coremark, libsodium, mibench, ostrich, polybench, pystone, wasm-r3 and others), each under its own license. The wasm-r3 group is unlicensed and would be excluded; the others need a per-suite check.
- Gate: authorship pass, access pass, artifact pass, data partial, compute fit pass, scale pass. The paper's dynamic analysis ran Wizard monitors on a Xeon Platinum 8168 server under Ubuntu 20.04.6. Coverage and instruction counts should not depend on the interpreter tier, so the portable Wizard interpreter can recompute them here, more slowly. Run times will differ by hardware, which is the dimension the paper says matters.

### 7. Whose Baseline Compiler is it Anyway?

- Venue: IEEE/ACM CGO 2024, published 2 Mar 2024, DOI 10.1109/CGO57630.2024.10444855.
- Authors: Ben L. Titzer, sole author (Software and Societal Systems Department, Carnegie Mellon University).
- Open access: https://arxiv.org/abs/2305.13241 (v2).
- Code and artifact: Wizard (Apache-2.0, as in candidate 1). Zenodo 10.5281/zenodo.10205323 (CC BY 4.0, 1.35 GB) holds engine builds, suites, scripts and data, including a Ryzen 9 data folder; each engine keeps its own license.
- Data and benchmarks: PolyBench/C (OSU), libsodium (ISC), Ostrich (MIT).
- Gate: authorship pass, access pass, artifact partial (engine builds are for x86-64 Linux), data pass, compute fit partial, scale partial. Wizard's own single-pass compiler and the value-tag study target x86-64 only and cannot run here. Other baseline tiers exist on arm64 (V8 Liftoff in Node 24; wasmtime Winch, which wasmtime's support-tier page calls complete for core Wasm on aarch64), so a cross-architecture version of the compile-time versus run-time tradeoff can be built without Wizard. The remaining engines were not checked.

### 8. RTBAS: Defending LLM Agents Against Prompt Injection and Privacy Leakage

- Venue: arXiv preprint 2502.08966 (v2, Feb 2025). No venue found; the CMU Parallel Data Laboratory lists it as an arXiv paper.
- Authors: Peter Yong Zhong, Siyuan Chen, Ruiqi Wang, McKenna McCall, Ben L. Titzer, Heather Miller, Phillip B. Gibbons. Titzer is 5 of 7 (Carnegie Mellon University).
- Open access: https://arxiv.org/abs/2502.08966.
- Code: none found. The paper text has no repository link, and a search found none.
- Data and benchmarks: AgentDojo (MIT).
- Gate: authorship pass, access pass, artifact fail, data pass, compute fit fail, scale fail. The agents run on GPT-4o and Claude, which are paid APIs; only the attention screener uses a small open model (OPT-125m). Local models of about 8B parameters would not stand in for the paper's agents. Result: fail.

### 9. Empowering WebAssembly with Thin Kernel Interfaces

- Venue: EuroSys 2025, published 30 Mar 2025, DOI 10.1145/3689031.3717470 (CC BY 4.0).
- Authors: Arjun Ramesh, Tianshu Huang, Ben L. Titzer, Anthony Rowe. Titzer is 3 of 4 (Carnegie Mellon University).
- Open access: https://arxiv.org/abs/2312.03858 (v4; v1 was titled "Stop Hiding The Sharp Knives: The WebAssembly Linux Interface").
- Code: https://github.com/arjunr2/WALI, MIT.
- Artifact and data: Zenodo 10.5281/zenodo.14920449, CC BY 4.0, one Ubuntu 22.04 virtual machine image of 16,056 MB. The data repository arjunr2/wali-eurosys25-data has no license file.
- Gate: authorship pass, access pass, artifact pass for the code, data fail (the image exceeds the 3 GB package budget; the data repository is unlicensed), compute fit fail. WALI passes Linux system calls through to the host kernel, so it needs Linux, and macOS cannot host it without a virtual machine. Result: fail.

### 10. Unveiling Heisenbugs with Diversified Execution

- Venue: Proceedings of the ACM on Programming Languages 9 (OOPSLA1), Article 94, published 9 Apr 2025, DOI 10.1145/3720428 (CC BY 4.0).
- Authors: Arjun Ramesh, Tianshu Huang, Jaspreet Riar, Ben L. Titzer, Anthony Rowe. Titzer is 4 of 5 (Carnegie Mellon University).
- Open access: https://users.ece.cmu.edu/~agr/resources/publications/Heisenbugs_OOPSLA_25.pdf (author copy; no arXiv version found).
- Code: https://github.com/arjunr2/beanstalk (data processing, no license file); the engine's runtime manager, https://github.com/SilverLineFramework/runtimemanager, has no license file on its default branch.
- Data: Zenodo 10.5281/zenodo.14933663, CC BY 4.0, 1,972.6 MB (processed `data.zip` 10.4 MB; raw `data-raw.zip` 1,953.5 MB).
- Gate: authorship pass, access pass, artifact partial (the processing code would have to be reimplemented; the engine and the cluster of different devices cannot be reproduced, and the paper says the cluster "is internally managed"), data pass, compute fit pass for re-analysis, scale pass for re-analysis. Result: survives only as a re-analysis of released outputs.

### 11. Unboxing Virgil ADTs for Fun and Profit

- Venue: workshop dedicated to Jens Palsberg's 60th birthday (JENSFEST), published 22 Oct 2024, DOI 10.1145/3694848.3694857 (CC BY 4.0).
- Authors: Bradley Wei Jie Teo, Ben L. Titzer. Titzer is 2 of 2 (Carnegie Mellon University).
- Open access: https://arxiv.org/abs/2410.11094.
- Code: https://github.com/titzer/virgil, Apache-2.0 (`rt/LICENSE` and `aeneas/LICENSE` at commit 44fe7d5f2578, 25 Nov 2026).
- Data: none beyond Virgil's own benchmarks (Apache-2.0).
- Gate: authorship pass, access pass, artifact pass, data pass, compute fit pass (Virgil's JVM build runs on the installed arm64 JDK, and its x86-64-darwin binaries run under Rosetta 2). There is nothing to reproduce: the paper says the performance impact was evaluated but "we don't include it". Result: survives, with no reported result as a baseline.

## Substance scores

Scored only for papers that survived the gate. Points are out of each criterion's weight.

| Paper | Scientific value /30 | Centrality /25 | Headroom /20 | Scale invariance /15 | Application and fit /10 | Total /100 |
|---|---|---|---|---|---|---|
| 2. Whamm (OOPSLA 2025) | 24 | 23 | 16 | 12 | 8 | 83 |
| 3. Splicer (preprint, 2026) | 17 | 25 | 14 | 10 | 9 | 75 |
| 6. Wasure (preprint, 2026) | 14 | 15 | 14 | 12 | 6 | 61 |
| 7. Baseline compilers (CGO 2024) | 17 | 15 | 14 | 11 | 4 | 61 |
| 1. Instrumentation (ASPLOS 2024) | 14 | 20 | 12 | 4 | 8 | 58 |
| 10. Heisenbugs, re-analysis only (OOPSLA 2025) | 14 | 10 | 12 | 9 | 5 | 50 |
| 11. Virgil ADTs (JENSFEST 2024) | 9 | 12 | 16 | 9 | 3 | 49 |

Basis for the scores:

- Whamm: the paper gives two explanations for its remaining overhead. It attributes the remaining advantage of handwritten Wirm monitors to the engine interface's binding and setup costs on short runs and to the Wirm monitors' denser data representations (Section 5.2.1), and part of the long-running overhead to the code quality of Wizard's baseline JIT, expecting an optimizing compiler to bring monitor code close to optimal (Sections 5.2.4 and 7). Running the same rewritten modules under baseline and optimizing tiers here can tell these apart, and the optimizing-compiler expectation has not been tested. It is his group's main instrumentation line, though he is not first or last author. Ratio metrics carry across machines, but the nearest tier here differs from the paper's.
- Splicer: newest and most central (senior author, and the component direction the Whamm paper names as future work), with the closest fit to tracing middleware. Only the microbenchmarks can run here, the harness must be rebuilt, and the paper is not yet peer reviewed.
- Wasure: a tool paper by a student with Titzer as second author. Hardware is the untested dimension, and the counts are deterministic.
- Baseline compilers: sole-authored, but the paper's own compiler cannot run here; a cross-architecture replication of the other engines is moderate in value.
- Instrumentation: first-authored and the foundation of Whamm's engine interface, but its main evidence needs Wizard's x86-64 Linux tiers.
- Heisenbugs: a statistical re-analysis is possible, but there is no new execution and he is fourth author on another lab's line of work.
- Virgil ADTs: no published result to compare against, and a workshop paper.

Application and fit compares each study with the study author's background: agent-tracing SDKs, AI tooling and retrieval over technical specifications, software engineering in industry, and research on verifying hallucinated citations.

## Winner: Debugging WebAssembly? Put Some Whamm on It! (OOPSLA 2025)

Why it won:

1. It has the highest substance score. It is also the only candidate with peer review, licensed code and artifact, released raw results, and a measured configuration (the rewriting target) that runs natively on this machine.
2. The paper states a condition it did not test, and this machine can test it. Section 5.2.4: "A significant portion of the gap for long-running programs is the code quality of Wizard's SPC JIT when compiling complex monitor code. We expect that in another engine with a more optimizing compiler, monitor code speed will approach optimal." Section 7: "we focused effort on prototyping in Wizard, which has advanced instrumentation, but no optimizing compiler." wasmtime (Pulley interpreter, Winch baseline, Cranelift optimizing) and V8 (Liftoff baseline, TurboFan optimizing) run the same rewritten module under baseline and optimizing tiers. Measuring handwritten rewriting monitors under the same tiers separates compiler code quality from the data-representation explanation in Section 5.2.1.
3. It is central to his current work. Whamm's engine target uses the non-intrusive instrumentation from the ASPLOS 2024 paper (the Whamm book cites that paper as its injection strategy). The 2026 Splicer preprint continues the same line, and Whamm releases continued through 2.0.1 on 30 Oct 2026.
4. It fits the study author's tracing background. Running independently built monitors (Whamm, handwritten Wirm, Wasabi) on the same execution gives a check of each tool's report against the others.

What will not be reproduced: the Wizard engine-interface experiments (Sections 5.2.2 and 5.2.3), the Pin comparison (Section 5.2.4), and anything that needs x86-64 Linux. The closest tier here to the paper's setting is Winch on aarch64, not Wizard's single-pass JIT on x86-64.

The paper considered first, the ASPLOS 2024 instrumentation paper, lost on scale invariance: its JIT and fast-interpreter results need Wizard's x86-64 Linux tiers. The winner builds directly on it, so the study can name it as the origin of the engine interface.

## Runner-up: Write Once, Instrument Anywhere (Splicer, 2026)

It has the highest centrality and the best fit, but four things hold it back:

- It was posted on 28 Oct 2026 and is not yet peer reviewed, so its numbers may change.
- Its headline system comparison needs Docker and Linux eBPF.
- The latency harness is not released.
- Its tier-1 and tier-2 builtins are pulled from a container registry at run time unless built locally.

It becomes the choice if the Whamm build fails on arm64 at Stage 5, or if the baseline lands outside tolerance for reasons that cannot be fixed.

## Toolchain check for the top two

Install documentation was read; nothing was installed.

### Whamm

- Whamm itself: there is no arm64 macOS release binary (the v2.0.1 assets are `whamm-linux-x86_64` and `whamm-macos-x86_64`). The README and the Whamm book install it by `cargo build --release` from a clone; crates.io also has whamm 2.0.1, so `cargo install whamm --version 2.0.1 --locked` is a second path. The artifact pins Whamm commit f7ffe1b10f68 for the paper's results.
- Rust: `rust-toolchain.toml` pins the stable channel with clippy and rustfmt. `build.rs` only bundles the provider YAML files and writes a man page; it makes no network calls. Dependencies include the wasmtime 50.0.3 crate (aarch64-apple-darwin is a wasmtime Tier 2 target) and wirm 5.2.0.
- Upstream CI builds and tests on ubuntu-latest only, so an arm64 macOS build is unverified until Stage 5.
- Runtime library: `whamm_core` builds with `rustup target add wasm32-wasip1` and `cargo build --target wasm32-wasip1 --release`. The artifact also ships a prebuilt `whamm_core.wasm`.
- wasmtime CLI: the release v51.0.0 includes `wasmtime-v51.0.0-aarch64-macos.tar.xz`. The documented one-line installer pipes a script into bash, which this project does not allow, so use the release tarball or `cargo install wasmtime-cli` instead.
- V8: Node 24.18.0 is installed, and `node --v8-options` lists `--liftoff-only`, `--liftoff` and `--wasm-tier-up`. The PolyBench binaries import `wasi_snapshot_preview1`; Node's built-in `node:wasi` module loads here and prints an experimental-feature warning.
- Comparators: Wasabi installs with cargo and runs in Node. The handwritten Wirm monitors (rewriting-instrumenter) are unlicensed, so they stay private.
- Skipped: the Whamm test suite expects Wizard and the OCaml reference interpreter (opam is not installed); the study does not use the test suite.

### Splicer

- Splicer itself: `cargo install splicer` (crates.io 2.4.1) or `cargo build --release`. There is no arm64 macOS release binary (the v2.4.1 assets are `splicer-linux-x86_64` and `splicer-macos-x86_64`).
- Upstream CI runs Build + Test on ubuntu-latest, macos-latest and windows-latest with `cargo build --locked` and `make test`, so macOS builds are exercised upstream.
- `rust-toolchain.toml` pins stable plus the wasm32-wasip1 target. Tier-3 and tier-4 builtins compile at splice time and need cargo and wasm32-wasip1 on PATH.
- Supporting tools have arm64 builds: wasm-tools 1.263.0 (`wasm-tools-1.263.0-aarch64-macos.tar.gz`), wac 0.12.0 (`wac-cli-aarch64-apple-darwin`), and wasmtime as above.
- The example submodule `component-interposition` is referenced by an SSH URL and would be cloned over HTTPS.

## Proposed slug

`wasm-monitor-overhead-across-compiler-tiers`

## Risks

1. Build: Whamm is CI-tested only on Linux, and its wasmtime crate dependency makes for a large build whose output size is unknown. Keep the Cargo target directory in the shared cache and prune it after the build.
2. Baseline fidelity: the paper's numbers for Whamm's rewriting target come from Wizard's single-pass JIT on x86-64, and the nearest tier here is Winch on aarch64. The baseline is therefore an exact re-scoring of the released means plus a qualitative ordering check, not a numeric match. The CSVs hold means only, so the paper's run-to-run variance cannot be recovered.
3. Comparator license: the handwritten rewriting monitors have no license. Running them privately keeps fidelity but limits what can be published; a Wirm reimplementation can be published but may not match the authors' versions.
4. Timing noise: this is a laptop with performance and efficiency cores. Runs need a fixed core policy, interleaved configurations, repeats and a thermal check, all stated before the seal.
5. Version drift: Whamm moved from the artifact's commit (2025) to 2.0.1 (Oct 2026), and the older commit may not build with Rust 1.97. Every result names the commit it used.
6. Sub-suite split: the paper splits the 29 PolyBench items into short, medium and long thirds by run time on its machine, and the order may differ here. The split rule is fixed before the seal.
7. Comparison with the paper: if the overhead does not shrink under an optimizing compiler, the result runs against the expectation stated in Section 5.2.4. It is then reported beside the differences in setup (compilers, instruction set, timing) and never as the headline.
8. Data terms: PolyBench's license requires its notice and carries an indemnity clause. The Wasm-R3-Bench programs in the same artifact stay out.
9. Disk: 27 GiB is free and heavy runs pause below 10 GB. Fetch only the needed artifact parts (Zenodo serves byte ranges) rather than the full 483 MB archive.

## Screened out before the gate

- "WebAssembly: How Low Can a Bytecode Go?" (ACM Queue, 2025): a practitioner article; no artifact found.
- "Can WebAssembly Be Software's Final Substrate?" (MPLR 2024): a keynote abstract.
- "Stop Hiding The Sharp Knives: The WebAssembly Linux Interface" (arXiv, 2023): the first version of candidate 9.
- "A fast in-place interpreter for WebAssembly" (OOPSLA 2022): outside the 2023 to 2026 window.

# Ideas: Whamm monitor overhead across compiler tiers

Everything below is proposed and unrun unless a line says otherwise. The paper, its claims and the released-output replay are summarised in GAP.md; sources and versions are in SOURCES.md. Exposure so far: the authors' released means for all 29 programs, and nothing measured on this machine.

## Candidates

| # | Idea | Pattern | Verdict |
|---|---|---|---|
| 1 | Run the same Whamm-rewritten modules under the baseline and the optimizing tier of wasmtime and of V8 | assumption ablation of a condition the paper names but did not test | chosen |
| 2 | Minimal-probe control from footnote 9, placed at Whamm's own sites and addresses | strongest equally informed control | folded into 1 as mechanism check M3 |
| 3 | Dense counter layout against Whamm's packed 32-byte records | assumption ablation of the "denser data representations" explanation | folded into 1 as secondary S2 |
| 4 | Change Whamm's emitter to put the record address in the memarg instead of a local, and rerun the baseline tiers | integration (a fix) | follow-up, only if M3 finds a gap |
| 5 | Compile time and code size of instrumented modules per tier, and the run length at which an optimizing tier pays for its compile time | efficiency trade-off | folded into 1 as secondary S3 |
| 6 | Pulley, wasmtime's interpreter, as a third tier | documented shift (interpreter against JIT) | folded into 1 as secondary S4, capped |
| 7 | Count `if`, `br_if` and `br_table` executions with an independent counter and compare with the branches monitors | failure taxonomy with an independent oracle | validation check only |
| 8 | Re-score the released means with other sub-suite splits and per-program spreads | fixed-budget re-evaluation of reported claims | rejected as a study |

1. Tier shift. The paper's numbers for Whamm's rewriting target all come from Wizard's single-pass compiler, and Section 5.2.4 expects an optimizing compiler to bring monitor code close to optimal. Here wasmtime offers Winch (baseline) and Cranelift (optimizing), and V8 13.6 in Node 24.18.0 offers Liftoff and TurboFan, all on aarch64. Running one rewritten module under both tiers of one engine holds the monitor, the program and the engine's runtime fixed and changes only the compiler. The released data already show that the shift from Wizard's interpreter to its JIT moves relative overhead up for global counters and down or flat for per-site records (GAP.md), so the direction under a new tier pair is an open question. The cost fits the budget (projected under Cost below). The main risks are building Whamm's 2025 commit on arm64 and run times of a few milliseconds.

2. Footnote-9 control. Footnote 9 describes a counter probe as six Wasm instructions: load, increment and store at an internal address. Rewriting each of Whamm's per-site sequences in its own output module into exactly that six-instruction form keeps every site, address and count identical and removes only Whamm's local round trip. The ratio of absolute overheads, Whamm over control, then measures what Whamm's emitted sequence costs under each tier. This tests "will approach optimal" directly, and it needs a small rewriter written here on the Apache-2.0 or MIT `wasmparser` and `wasm-encoder` crates. It would not answer the tier question alone, so it serves as a mechanism check for idea 1.

3. Layout. Section 5.2.1 credits the Wirm monitors' "denser data representations" for part of their advantage. The same control as idea 2, with counters packed as 4-byte words in site order instead of at byte 28 of 32-byte records, separates layout from instruction sequence. It costs one more variant of one monitor (hotness), so it runs as a secondary measure.

4. Emitter fix. If idea 2 shows that the local round trip costs time on a baseline tier, emitting the constant address directly is a small change to Whamm's emitter at the Apache-2.0 commit `2710be78cbc0`. It depends on that result, so it is a follow-up rather than a study now.

5. Compile-time trade-off. NEAR's July 2026 report on metered contracts calls compile time "one of the decisive factors" in shipping Winch rather than Cranelift. Timing `wasmtime compile` and V8's eager compilation per tier, plus code size, comes almost for free with idea 1 and gives the run length at which the optimizing tier's extra compile time is repaid.

6. Pulley. The ASPLOS 2024 paper found relative overhead much lower in Wizard's interpreter than in its JIT, with comparable absolute overhead. Pulley gives the same comparison inside a second engine. An interpreter is slow on instrumented code, so it runs on a capped subset, and only if the release binary supports the `pulley64` target.

7. Branch-monitor audit. `branches.mm` matches `br_if` but not `if` (GAP.md, Weakness), while the Wirm monitor instruments both. An independent count of the three branch kinds would turn this code-reading finding into a measured difference. It runs against the paper's Table 2 description, so it would be recorded as a difference in setup in the validation notes and never as a headline result.

8. Re-scoring. The CSVs hold means only, so per-program variance cannot be recovered from them, and a new split of 29 means adds little. The useful part is already done as released-output replay (GAP.md).

## Novelty check

| Date | Source and query | Result | Relevant hits |
|---|---|---|---|
| 30 Nov 2026 | Semantic Scholar Graph API, citations of the paper (DOI 10.1145/3763124, paper id 768b99f7fff08cacf1063cf66b0f918590b3e59c): https://api.semanticscholar.org/graph/v1/paper/768b99f7fff08cacf1063cf66b0f918590b3e59c/citations | 3 citing works | Mystra, https://arxiv.org/abs/2607.12308 (taint analysis for JavaScript and Python); Kocourek et al., MPLR 2026, https://doi.org/10.1145/3828170.3828176 (copy-and-patch baseline JIT for R, instrumentation stencils added at JIT compile time); Xu, Ma, Cao, APSEC 2025, https://doi.org/10.1109/APSEC66846.2025.00062 (module splitting) |
| 30 Nov 2026 | OpenAlex, works citing W4414978540: https://api.openalex.org/works?filter=cites:W4414978540 | 3 citing works | Wasure, https://arxiv.org/abs/2602.05488 (benchmarking toolkit; Carissimi and Titzer); Mystra; Kocourek et al. Union with Semantic Scholar: 4 works |
| 30 Nov 2026 | Semantic Scholar, citations of the ASPLOS 2024 instrumentation paper (DOI 10.1145/3620666.3651338): https://api.semanticscholar.org/graph/v1/paper/56386e525c37d278b787ccdfbb606bbab2ad64da/citations | 14 records | By title, none concerns compiler tiers. Closest by title: Wastrumentation (filed under a wrong title in Semantic Scholar, DOI 10.4230/LIPIcs.ECOOP.2025.23), Nakata and Matsubara's runtime-neutral instrumentation poster (https://doi.org/10.1109/SEC62691.2024.00068), and "Non-intrusive Coverage Measurement on Applications Compiled to WebAssembly" (https://doi.org/10.1109/DASC70579.2026.11788040). A search for the last one found no full text, so it was judged by title only |
| 30 Nov 2026 | Exa web search: "paper measuring WebAssembly instrumentation overhead under baseline versus optimizing JIT compiler tiers (Liftoff, TurboFan, Winch, Cranelift)" | 9 results | The paper itself, the ASPLOS 2024 and CGO 2024 papers, Wasabi, the V8 compilation-pipeline page, the wasmtime baseline-compilation RFC, an interpreter paper and a blog post on Cranelift; none measures instrumented code across tiers |
| 30 Nov 2026 | Exa: "Whamm instrumentation rewriting target evaluated on wasmtime or V8 TurboFan optimizing compiler overhead 2026" | 8 results | The paper, the artifact, the Whamm repository and two book pages, the V8 pipeline page, a WasmCon 2025 talk listing and WasmCon 2024 slides. The book's injection-strategies page (https://ejrgilbert.github.io/whamm/intro/injection_strategies.html) was read and has no tier measurement; the talk page did not load and the 2024 slides were not read |
| 30 Nov 2026 | Exa: gas metering across wasmtime, Cranelift, Winch and wasmi | 8 results | NEAR report (https://blog.nearone.org/research/2026/07/01/replacing-nears-contract-vm-with-wasmtime.html), wasmtime issue #4109 (https://github.com/bytecodealliance/wasmtime/issues/4109), wasmi issue #1088 (https://github.com/wasmi-labs/wasmi/issues/1088), wasm-instrument PR #34 (https://github.com/paritytech/wasm-instrument/pull/34); metering costs and compile times, no monitor measured under two tiers |
| 30 Nov 2026 | Exa: JVM instrumentation and JIT interference (observer effect, DiSL, Graal) | 6 results | Zheng et al. 2015 (https://doi.org/10.1145/2814270.2814281), Basso et al. 2023 (https://doi.org/10.1145/3591473), Marr's 2024 note on instrumentation-based JVM profilers; Java only |
| 30 Nov 2026 | Exa: the authors' later work (Gilbert, components, Splicer) | 8 results | Splicer, https://arxiv.org/abs/2610.38682; its PDF was searched for Cranelift, Winch, Liftoff, TurboFan and tier, and "tier" there means capability tiers |
| 30 Nov 2026 | GitHub issue search in ejrgilbert/whamm for wasmtime, overhead, cranelift, v8, merged | 5, 1, 1, 0 and 5 issues | Version bumps, a test framework, a format check, and #248 "Rewriting is slow for larger modules" (instrumentation time) |
| 30 Nov 2026 | Wastrumentation paper and appendix, downloaded; setup and cross-engine passages read (https://drops.dagstuhl.de/storage/00lipics/lipics-vol333-ecoop2025/LIPIcs.ECOOP.2025.23/LIPIcs.ECOOP.2025.23.pdf) | 1 paper | Node 22.5.1 and Wasmtime 30.0.2 with no compiler-tier setting reported; overhead "within the same order of magnitude" across the two engines |

The raw Semantic Scholar and OpenAlex responses are kept in `private/notes/search-records/`.

No work found runs the same rewritten Wasm monitors under the baseline and optimizing tiers of one engine. The nearest results become parts of the design rather than competitors:

- The paper's own Wasabi check (footnote 11 and the released `v8` and `v8-prod` rows, GAP.md) is the template: same monitors, two V8 tiers. The study applies it to Whamm's rewriting output, where for inline monitors the compiler sees all the monitor code, unlike Wasabi's JavaScript callbacks.
- The ASPLOS 2024 interpreter-against-JIT result is the reason the primary endpoint compares monitor cost with application cost instead of reporting relative overhead alone. Pulley (S4) repeats that comparison in wasmtime.
- CGO 2024's feature table (constant tracking in Liftoff and the SPC) gives the predictions for mechanism check M2.
- Wastrumentation compared two engines without reporting a compiler-tier setting; this study fixes the tier inside each engine instead.

## Chosen hypothesis

### Question

When one Whamm-rewritten module moves from the baseline to the optimizing tier of the same engine, does the monitor's cost shrink faster or slower than the application's own run time, and is the remaining monitor code as cheap as a minimal probe at the same sites?

### Mechanism and predictions

Each inline probe does two kinds of work: instructions that compute and address the update, and the state traffic itself, a load and a store of a counter the program never reads. A compiler can shrink the first. It can shrink the second only where it can keep a counter in a register between updates, for example one global incremented at every instruction of a basic block. Per-site records are each touched once per pass through their site, so their loads and stores stay.

- Code-quality account (Section 5.2.4): if the baseline compiler's handling of the probe instructions is what makes monitors expensive, the optimizing tier cuts monitor cost by more than it cuts application time, so k < 0.91.
- State-traffic account: if the counter loads and stores set the cost, the optimizing tier speeds up the application more than the monitor, so k > 1.10.
- Tie: 0.91 ≤ k ≤ 1.10, meaning the tier scales both alike.

Here k = (RO_opt - 1) / (RO_base - 1), with RO = Ti/Tu measured on the same tier. It is the factor by which monitor cost per unit of application time changes between tiers, and unlike the ratio of relative overheads it does not shrink toward 1 when overheads are small. Three compiler features decide the code-quality account: folding the record base that Whamm passes through a local, keeping the extra memory's base in a register, and removing repeated loads of a counter global. For the SPC they are known from its source. For Liftoff, CGO 2024 lists constant tracking. For Winch nothing is known yet. M2 checks all three per tier.

### Design

- Engines and tiers. wasmtime 51.0.0 (release tarball for aarch64 macOS) with `-C compiler=winch` (baseline) and `-C compiler=cranelift` (optimizing). Node 24.18.0 (V8 13.6.233.17) with `--liftoff-only` (baseline) and `--no-liftoff` (optimizing), both with `--no-wasm-lazy-compilation` so that compilation ends before timing starts.
- Inputs. The artifact's 29 PolyBench/C medium binaries and monitor scripts at artifact commit `e393f5eb6d82`, with Whamm at the artifact's commit `f7ffe1b10f68` (fallback `2710be78cbc0`, GAP.md). Whamm is invoked as in `run-exp.py`: `--core-lib` with the artifact's `whamm_core.wasm`, `--user-libs` for cache-sim and loop-tracer, and `--no-report` for timed modules.
- Monitors. Primary class (inline probes, no calls): icount and imix (counters in globals), hotness, basic-blocks and instr-coverage (per-site records in the extra memory). Contrast class: branches (inline `br_if` counters plus map calls at `br_table`), cache-sim, call-graph and loop-tracer (library calls). mem-access is left out. It had a relative overhead of 342.32 on the Wizard JIT and 12 of 29 interpreter timeouts, and it makes a map update on every memory access.
- Development slice and evaluation cohort, fixed now. The development slice is the programs at positions 3, 9, 15, 21 and 27 of the artifact's `sorted.txt`: gesummv, trmm, syr2k, adi and lu (0.015 to 0.175 s on the released Wizard JIT means). It serves the build, the noise check, the disassembly, the baseline-fidelity ordering and the rewriter validation before the seal. The evaluation cohort is the other 24 programs, and no evaluation-cohort run happens before the seal.
- Timing. Execution of `_start` only, in process, with a monotonic clock. wasmtime modules are compiled ahead of time, and V8 compiles eagerly before the timer starts. For each program, module variant and tier: one warm-up run and five timed runs, each on a fresh instance, with the median kept. A timed cell must have a coefficient of variation of at most 5%. Where the development slice shows that single runs are too short for this, the protocol fixes a number of back-to-back runs per sample.
- Correctness. Each report-enabled module runs once per tier, untimed. Its report and the program's own output must be byte-identical across the four tiers, and the program output must match the uninstrumented run. Any difference fails that pair.

### Primary endpoint and decision rule

K_e is the geometric mean of k over the 24 evaluation programs and the five primary monitors, computed separately for wasmtime and for V8. Pairs with RO_base below 1.05 are dropped, because k is undefined when the overhead is within noise; the protocol reports how many. The 95% interval comes from a cluster bootstrap over programs: 10,000 resamples, each resampled program keeping all its monitors, with the seed fixed in the protocol.

- Code-quality account supported: K_e below 0.91 with the interval below 1.00, in both engines.
- State-traffic account supported: K_e above 1.10 with the interval above 1.00, in both engines.
- Tie: the interval inside [0.91, 1.10] in both engines.
- Anything else is engine-specific or inconclusive (GAP.md, Outcomes).

### Mechanism checks and secondary measures

- M1, class split. K_e separately for the global class (icount, imix) and the per-site class (hotness, basic-blocks, instr-coverage), Holm-adjusted over the four class and engine tests. If the classes land on opposite sides of the tie band, the pooled K_e is not interpreted alone and the class results are the finding.
- M2, instructions per probe. For one fixed probe site per primary monitor in a development-slice program, count the machine instructions each tier emits (`wasmtime objdump` on the compiled module; V8's `--print-wasm-code` if this Node build prints code). Record whether the local-carried base is folded, whether the extra memory's base stays in a register, and whether repeated loads of the same global are removed. The code-quality account predicts that the class with the larger drop in instructions per probe has the lower K.
- M3, footnote-9 control. G_t is A_Whamm over A_control at tier t, for the per-site class, where A is absolute overhead Ti - Tu. The control is Whamm's own output with each per-site sequence rewritten to the six-instruction form at the same address, and the final probe memory must be byte-identical to Whamm's. "Approach optimal" holds in an engine if G_opt ≤ 1.10. If G_base ≥ 1.25 while G_opt ≤ 1.10, the baseline tier is where Whamm's emitted sequence costs time, and idea 4 becomes the next step.
- S1: k and RO_opt/RO_base for every monitor, contrast class included, reported as descriptive results.
- S2: L_t, the absolute overhead of the control with Whamm's record layout over the control with dense 4-byte counters, for hotness.
- S3: compile time and compiled size per tier for uninstrumented and instrumented modules, and the break-even run time.
- S4: Pulley as a third wasmtime tier on a capped subset, compared with the released interpreter-to-JIT shifts.
- S5: the Wirm handwritten monitors under the four tiers, built and run inside `private/` only, with numbers published and nothing else.
- S6: k by thirds of the evaluation cohort (split by Winch uninstrumented time, rule fixed at the seal), because Section 5.2.4 is about long-running programs.

### What counts as useful, a tie and a failure

These are the definitions in GAP.md, Outcomes. In short: a directional K in both engines, in either direction, is useful, and so is an engine-specific result that M2 explains. An interval inside [0.91, 1.10] in both engines is a tie. A build, run, correctness, noise or cohort problem that stops the comparison is a failure. A result against the paper's expectation is written up as a difference in setup.

### What an expert learns, and the likely objection

The study tells an engine or instrumentation expert whether the overhead of Whamm's rewritten monitors on production engines comes from baseline-compiler code quality, which an optimizing tier removes, or from counter traffic that no tier removes. It also names which compiler features decide this. That bears directly on the paper's Section 5.2.4 expectation, on where Whamm's emitter should change, and on whether relative overheads reported on a baseline tier transfer.

The most likely objection is that PolyBench medium programs run for milliseconds here, so the result is noise-limited, and that footnote 9's one-instruction counter is an x86 idea, because aarch64 has no add-to-memory instruction. The design answers both. Timing is in process, execution only, behind a coefficient-of-variation floor checked on the development slice before the seal. The footnote-9 control is compiled for the same ISA, so G compares like with like, and the minimal counter on aarch64 is a load, an add and a store.

### Cost

This is a projection, not a measurement. The released Wizard JIT means for the 24 evaluation programs sum to 1.64 s uninstrumented and 268.6 s across the nine monitors per pass. At that speed, four tiers times six runs would take about 1.8 hours, and the controls (M3 and S2) about 0.8 hours more. Compiled code may run faster than the SPC's (supplement Table 1: wasm2c machine code ran a median 4.12 times faster than the Wizard JIT on the paper's machine). If the development slice projects more than 4 hours, the protocol cuts in this order: S4, then S5, then the contrast class down to three timed runs.

### Commands (unrun)

Run from the package root. None of these has been run.

```
rustup target add wasm32-wasip1
curl -L -o ../../cache/wasmtime-v51.0.0-aarch64-macos.tar.xz https://github.com/bytecodealliance/wasmtime/releases/download/v51.0.0/wasmtime-v51.0.0-aarch64-macos.tar.xz
tar -xJf ../../cache/wasmtime-v51.0.0-aarch64-macos.tar.xz -C ../../cache
(cd private/src-clone/whamm && git checkout f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b && RUSTUP_TOOLCHAIN=stable cargo build --release)
private/src-clone/whamm/target/release/whamm instr --core-lib private/src-clone/artifact/resources/monitors/whamm/utils/whamm_core.wasm --script private/src-clone/artifact/resources/monitors/whamm/dsl/hotness.mm --app private/src-clone/artifact/resources/suites/polybench/gesummv.wasm --no-report -o private/out/whamm/hotness/gesummv-noreport.wasm
private/src-clone/whamm/target/release/whamm instr --core-lib private/src-clone/artifact/resources/monitors/whamm/utils/whamm_core.wasm --script private/src-clone/artifact/resources/monitors/whamm/dsl/hotness.mm --app private/src-clone/artifact/resources/suites/polybench/gesummv.wasm -o private/out/whamm/hotness/gesummv-report.wasm
../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime compile -C compiler=winch -W multi-memory=y -o private/out/cwasm/winch/hotness-gesummv.cwasm private/out/whamm/hotness/gesummv-noreport.wasm
../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime compile -C compiler=cranelift -W multi-memory=y -o private/out/cwasm/cranelift/hotness-gesummv.cwasm private/out/whamm/hotness/gesummv-noreport.wasm
../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime objdump private/out/cwasm/winch/hotness-gesummv.cwasm
../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime run -C compiler=winch -W multi-memory=y --env TO_CONSOLE=true --preload whamm_core=private/src-clone/artifact/resources/monitors/whamm/utils/whamm_core.wasm private/out/whamm/hotness/gesummv-report.wasm
node --liftoff-only --no-wasm-lazy-compilation scripts/v8_time.mjs private/src-clone/artifact/resources/monitors/whamm/utils/whamm_core.wasm private/out/whamm/hotness/gesummv-noreport.wasm
node --no-liftoff --no-wasm-lazy-compilation scripts/v8_time.mjs private/src-clone/artifact/resources/monitors/whamm/utils/whamm_core.wasm private/out/whamm/hotness/gesummv-noreport.wasm
```

`scripts/v8_time.mjs`, the in-process wasmtime timer and the footnote-9 rewriter are proposed and not yet written; they are written, read and tested on the development slice at Stage 5. The same `whamm instr` and compile commands repeat for every program and monitor, with `--user-libs cache=private/src-clone/artifact/resources/monitors/whamm/utils/cache.wasm` for cache-sim and `--user-libs tracer=private/src-clone/artifact/resources/monitors/whamm/utils/tracer.wasm` for loop-tracer.

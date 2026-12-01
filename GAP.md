# Gap: Whamm monitor overhead across compiler tiers

Paper: E. Gilbert, M. Schneider, Z. An, S. Thalanki, W. Bowman, A. Y. Bai, B. L. Titzer, H. Miller, "Debugging WebAssembly? Put Some Whamm on It!", PACMPL 9 (OOPSLA2), Article 346, 2025, final version (SOURCES.md). Page numbers are the paper's own (346:n). Nothing in this file was measured on this machine. The only numbers computed here are re-scorings of the authors' released means, labelled released-output replay, from `scripts/replay_released_csvs.py` (output `results/released-replay/replay-2026-11-30.json`) and `scripts/replay_wasabi_tiers.py` (output `results/released-replay/wasabi-tiers-2026-11-30.json`).

## Demonstrated

Whamm is a language for writing Wasm monitors, with two compilation targets: bytecode rewriting through the Wirm library, and wei, an engine interface where a monitor module's export names carry the match rules (Figs. 3 to 6, 346:10 to 346:13). Table 2 (346:18) lists ten monitors. The paper says the rewriting target "can run instrumented programs everywhere" (346:1).

Performance setup (346:17 to 346:23):

- PolyBench/C with the medium dataset, 29 programs. Each time is the mean of five runs with a 10-minute timeout. In the artifact (`src/run/run-exp.py`, `runN`) every run is one `hyperfine --runs 1` call, so each time is whole-process wall time and includes engine start-up and compilation.
- Wizard 25β.2717, V8 13.6.0, wasm2c 1.0.34, Pin 3.31, gcc 13.2.0 at -O2, on two Xeon Platinum 8168 CPUs at 2.70 GHz with 384 GiB of RAM.
- Relative overhead is Ti/Tu (Figs. 8 and 9). Absolute overhead is Ti - Tu (Figs. 10 and 11). Programs are split into thirds by uninstrumented Wizard JIT time (pandas `qcut` in the artifact's `src/plot/utils.py`).
- Every Whamm-rewriting and Wirm-rewriting number comes from one engine: Wizard's interpreter and Wizard's single-pass JIT (SPC) on x86-64. The monitors ran "in their most-optimized configuration on the Wizard JIT", and Wasabi ran on V8 with `--liftoff-only` "for a fair comparison" (346:18).

The claims this study tests, quoted:

1. Section 5.2.1 (346:19): "The Wirm monitors also use denser data representations specialized to the monitor's needs, giving another advantage for some speedup. However, even with these advantages, the Whamm general-purpose framework is competitive with manual rewriting for all monitors on both the rewriting and engine targets."
2. Section 5.2.4 (346:22), on the gap to Pin for imix, icount and cache_sim: "A significant portion of the gap for long-running programs is the code quality of Wizard's SPC JIT when compiling complex monitor code. We expect that in another engine with a more optimizing compiler, monitor code speed will approach optimal."
3. Footnote 9 (346:16): an inlined wei counter costs five machine instructions in the SPC, and "With some folding and better instruction selection in an optimizing compiler, this could be a single instruction."
4. Section 7 (346:25): Wizard has "advanced instrumentation, but no optimizing compiler", and "an optimizing compiler would further optimize application and monitor code together".

Released-output replay of the two CSVs in the artifact (8,526 and 7,627 rows, hashes in SOURCES.md), Whamm rewriting against the Wirm rewriting monitors. RO is the geometric mean of Ti/Tu over 29 programs. G is the ratio of absolute overheads, Whamm over Wirm, per third (short, medium, long; 10, 9 and 10 programs). The last column is the ratio of Whamm's RO on the JIT to its RO on the interpreter.

| Monitor | RO Whamm, JIT | RO Wirm, JIT | RO Whamm, interpreter | G on JIT by third | JIT RO over interpreter RO |
|---|---|---|---|---|---|
| hotness | 20.28 | 15.50 | 30.44 | 1.77, 1.24, 1.08 | 0.67 |
| instr-coverage | 38.51 | 51.88 | 64.87 | 1.05, 0.68, 0.55 | 0.59 |
| basic-blocks | 3.28 | 2.85 | 3.13 | 1.26, 1.26, 1.22 | 1.05 |
| icount | 12.83 | 13.48 | 5.67 | 0.99, 1.00, 0.87 | 2.26 |
| imix | 10.70 | 10.78 | 5.60 | 0.99, 1.00, 0.98 | 1.91 |
| branches | 3.83 | 2.78 | 2.82 | 1.23, 1.66, 2.28 | 1.36 |
| cache-sim | 33.07 | 33.09 | 39.72 | 1.01, 1.00, 0.99 | 0.83 |
| call-graph | 8.03 | 10.92 | 3.54 | 0.60, 0.75, 0.79 | 2.27 |
| loop-tracer | 7.19 | 7.18 | 5.06 | 1.01, 0.99, 1.00 | 1.42 |
| mem-access | 342.32 | 1472.34 (25 of 29 programs) | 877.87 (17 of 29; 12 timed out) | 0.18, 0.19, 0.21 | not comparable |

Two readings matter for the gap:

- Report flushing is a large share of Whamm's cost on short programs: for hotness on the JIT, the median share of Whamm's absolute overhead spent flushing is 0.68 on the shortest third (10 programs) and 0.08 on the longest third (10 programs), computed from the artifact's `--no-report` runs.
- From Wizard's interpreter to its JIT, uninstrumented programs speed up by a median of 9.20 times (range 0.96 to 18.54, 29 programs), and Whamm's relative overhead moves in opposite directions by monitor. It roughly doubles for the two monitors that count in globals (icount 2.26, imix 1.91) and falls or stays flat for the three that write per-site records (hotness 0.67, instr-coverage 0.59, basic-blocks 1.05). Monitors that call a library go both ways (call-graph 2.27, loop-tracer 1.42, cache-sim 0.83). So in the paper's own data the tier effect already depends on how a monitor reaches its state.

## Reproducible here

| Item | Status here | Label |
|---|---|---|
| Re-scoring of the released means (the table above) | Done; both CSV hashes match the artifact at commit `e393f5eb6d82` | released-output replay |
| The paper's figures as numbers | Not reproducible: Wizard's JIT and fast interpreter are built only for x86-64 Linux (SELECTION.md), the CPU here is an Apple M4 Pro (arm64), and the paper's engines are not the ones available here | not attempted |
| Whamm-rewritten modules for 29 programs and 9 monitors | Expected to work, unrun. Whamm at the artifact commit `f7ffe1b10f68` has no `Cargo.lock`, and its `build.rs` always runs `cargo build --target wasm32-wasip1 --release` inside `whamm_core`, whose `rust-toolchain.toml` asks for nightly. Plan: `RUSTUP_TOOLCHAIN=stable` plus the `wasm32-wasip1` target; `whamm_core` uses no nightly features. Fallback: commit `2710be78cbc0` (Apache-2.0), which emits the same per-site pattern (checked in `redefine_offset` and `emit_addr` at both commits) | unrun |
| Running those modules on wasmtime (Winch, Cranelift, Pulley) and on V8 13.6.233.17 in Node 24.18.0 (`--liftoff-only`, `--no-liftoff`) | Expected from the tools' documentation, unrun. The rewritten modules keep probe state in an extra memory, so every engine and tier needs multi-memory; the wasmtime tiers page lists multi-memory as supported for Winch on aarch64 | unrun |
| wei engine target (Sections 5.2.2 and 5.2.3, Fig. 9), Wizard-native monitors, Pin (Figs. 10 and 11) | Not reproducible here: Wizard JIT and Pin need x86-64 Linux | not attempted |
| Wirm handwritten monitors under the same tiers | Possible only inside `private/`: `rewriting-instrumenter` at `2f23d7b` has no license. Measurements could be published, the code and its output modules could not | unrun |

Baseline fidelity has no numeric target, because no tier here matches the SPC on x86-64. The pre-seal check is qualitative: on the development slice, the order of monitors by relative overhead under Winch is compared with the released Wizard JIT order (mem-access 342.32, instr-coverage 38.51, cache-sim 33.07, hotness 20.28, icount 12.83, imix 10.70, call-graph 8.03, loop-tracer 7.19, branches 3.83, basic-blocks 3.28). The tolerance goes into BASELINE_FIDELITY.md before anything runs.

## Weakness

The paper gives compiler code quality as the reason for the remaining overhead and expects an optimizing compiler to remove it, but every rewriting measurement uses one baseline compiler on one ISA. The expectation is untested, and code reading shows why the answer is not obvious.

1. What Whamm emits for per-site state. At each probe site the emitter writes the record base into a local (`u32.const` then `local.set`, `redefine_offset` in `src/emitter/rewriting/visiting_emitter.rs`) and reads it back with `local.get` before every load and store (`emit_addr` in `src/emitter/memory_allocator.rs`), with alignment hint 0 and the field offset in the memarg. Report records are packed back to back in a separate memory: a 4-byte list pointer, a 13-byte probe header, an 11-byte variable header, then the value (`src/lang_features/alloc_vars/rewriting.rs`), so a `u32` counter sits at byte 28 of a 32-byte record. The Wirm hotness, basic-blocks and icount monitors use 16-byte records (function id, pc, `i64` count) at constant addresses, also in a separate memory (`src/monitor.rs` in the private clone). Whether Whamm's local round trip costs time depends on the compiler. Wizard's SPC tracks constants through locals, so there it folds away (the `local.set` and `local.get` handlers in `SinglePassCompiler.v3`, lines 1120 to 1230). The CGO 2024 baseline-compiler study (Fig. 3) lists constant tracking for V8's Liftoff. Winch is not in that table.
2. How the paper's compiler reaches monitor state. The SPC keeps the base of memory 0 in a register but reloads the base of any other memory on every access, in four dependent loads, under the comment "XXX: cache the base register for memories > 0" (lines 2074 to 2140). A mutable global is reached through the instance and a globals array (lines 1120 to 1230). icount and imix count in globals; hotness, basic-blocks and instr-coverage write per-site records in the extra memory. The Wizard JIT numbers therefore mix Whamm's design with the SPC's handling of these two access paths, and the interpreter-to-JIT shift in the table above splits along the same line.
3. Timing. Ti and Tu include compilation. Uninstrumented programs take 12 to 371 ms on the Wizard JIT, so a tier comparison has to time execution apart from compilation: an optimizing compiler spends longer on a heavily instrumented module. NEAR's July 2026 report on metered contracts says "Compile time was one of the decisive factors" in shipping Winch rather than Cranelift.

Setup differences that limit the Whamm-against-Wirm and Whamm-against-Pin comparisons, but not the tier question:

- `branches.mm` matches `wasm::*_if:before`. Rule parts are glob patterns split on `|` (`is_match` in `src/parser/provider_handler.rs`), and the `if` event is named `if`, so the rule matches `br_if` and not `if`. The Wirm branch monitor instruments `if`, `br_if` and `br_table`, and Table 2 lists select, br, br_if and br_table. Whamm's `br_table` probe also updates a map through calls into `whamm_core`.
- The Pin tools run as `pin -t <tool> -- <app>` with no tool arguments (`run-exp.py`, lines 936 to 937), so Pin's cache geometry was not checked against Whamm's cache library (4 ways, 128-byte blocks, 2047 sets).
- The CSVs hold means only, so run-to-run variance cannot be recovered; 267 of 8,526 rows and 160 of 7,627 rows are marked timed out. The CSV base times also differ from supplement Table 1 (Wizard JIT: median +0.8%, range -4.6% to +36.4%, 29 programs), so the supplement table was not computed from these CSV means.

## Prior work

No study was found that runs the same rewritten Wasm monitors under the baseline and the optimizing tier of one engine. Searches and dates are in IDEAS.md. The closest work:

- The paper itself checked the tier for Wasabi only. Footnote 11 (346:18): "Wasabi instrumentation overhead is dominated by the context switching between JS and Wasm execution, not the compiler tier." The released CSV has Wasabi under `--liftoff-only` (`v8`) and under default V8 tiering (`v8-prod`) for 7 of 10 monitors. The geometric mean of instrumented time, `v8-prod` over `v8`, is 1.000 to 1.006 for six monitors and 0.898 for loop-tracer, 29 programs each (released-output replay). There are no uninstrumented V8 rows, so no relative overhead can be formed.
- ASPLOS 2024, Section 5.4 (Titzer et al.): in Wizard, relative overhead is much lower in the interpreter than in the JIT, while absolute overhead is comparable (branch monitor: mean 2.6 s in the interpreter, 2.3 s in the JIT). It covers engine-level probes, one engine, and interpreter against baseline JIT, with no optimizing tier.
- CGO 2024 (Titzer): six baseline compilers compared by design features; constant tracking "measurably improves code quality". It does not cover instrumentation code or Winch.
- Wastrumentation (ECOOP 2025): Node 22.5.1 and Wasmtime 30.0.2; its "Forward" analysis overhead stays "within the same order of magnitude" across the two engines (Section 4.5.4 and its appendix D). The engines differ, no compiler-tier setting is reported for either, and the Node results are medians of 30 runs inside one Node instance (Section 4.5.2).
- Wasabi (ASPLOS 2019): one engine, Firefox 63 nightly.
- JVM profiling: bytecode instrumentation changes what the JIT optimizes (Machkasova et al. 2009; Zheng, Bulej and Binder 2015; Basso et al. 2023; Burchell, Larose and Marr 2024). The Whamm paper cites three of these (346:2, 346:24). These are Java results, not Wasm rewriting across tiers.
- Gas metering in production engines: NEAR's only Cranelift-against-Winch numbers for metered contracts are compile times (its execution numbers compare Wasmtime with NearVM), and one pathological contract grew 8.5 times from injected metering. A comment on wasmtime issue #4109 reports engine fuel overhead of 10 to 25% without interrupts and 24 to 34% with them, on that commenter's microbenchmarks. wasm-instrument PR #34 adds a mutable-global gas counter, and wasmi issue #1088 notes that wasmi meters fuel on its internal bytecode after its own optimizations. None measures a monitor under two tiers of one engine.
- Works citing the paper (Semantic Scholar and OpenAlex, union of 4): Mystra (taint analysis for JavaScript and Python), Kocourek et al. at MPLR 2026 (a copy-and-patch baseline JIT for R that adds instrumentation stencils at JIT compile time), Xu, Ma and Cao at APSEC 2025 (module splitting), and Wasure (a benchmarking toolkit by Carissimi and Titzer). None compares compiler tiers for instrumented code.
- The authors' later work: Splicer (arXiv 2610.38682) interposes on component calls. A keyword search of its text for Cranelift, Winch, Liftoff, TurboFan and tier found only capability tiers, not compiler tiers.
- The Whamm issue tracker: searches for wasmtime, overhead, cranelift, v8 and merged return version updates and issue #248, "Rewriting is slow for larger modules", which concerns instrumentation time.

## Outcomes

These apply to the study chosen in IDEAS.md. Its primary endpoint is k, the factor by which an inline monitor's cost per unit of application time changes when the same module moves from the baseline to the optimizing tier of one engine.

- Useful: in both engines, k falls outside the tie band [0.91, 1.10] and its 95% interval sits on one side of 1.00, in either direction. Below the band, the optimizing tier cuts monitor cost more than application cost, which is the direction Section 5.2.4's account predicts if baseline code quality is what inflates monitor cost. Above it, monitor cost shrinks less than the application, so relative overheads measured on a baseline tier understate the overhead on an optimizing tier. An engine-specific result also counts as useful when the disassembly check names the compiler difference behind it.
- Tie: in both engines, the 95% interval for k lies inside [0.91, 1.10]. Then relative overheads measured on a baseline tier carry over to the optimizing tier for inline monitors.
- Failure: the comparison cannot be made. Whamm does not build at either commit; rewritten modules fail to validate or trap on any tier; probe counts differ between tiers; repeat-to-repeat variation stays above 5% (coefficient of variation) for more than a quarter of program and monitor pairs after the repetition rule; fewer than 15 of the 24 evaluation programs remain usable; or the run exceeds the CPU budget. A failure is reported with its blocker, and SELECTION.md names the fallback paper.
- Inconclusive: the interval is wider than plus or minus 10% in log terms, crosses a band edge, or the engines disagree without an explanation from the disassembly check.
- A result that runs against the paper's expectation is reported as a difference in setup (aarch64, Winch or Liftoff in place of the SPC on x86-64, execution-only timing) and is not the headline.

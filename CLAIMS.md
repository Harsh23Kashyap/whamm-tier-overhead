# Claims ledger: Whamm monitor overhead across compiler tiers

Each sentence and number meant for the site or the email is listed below with its evidence label and its evidence. `claims.json` holds the same 35 claims in machine-readable form, and `python3 scripts/check_claim_evidence.py` resolves every pointer, checks each display value against its claim's text and checks the rerun labels. On 1 Dec 2026 it reported 35 claims and 0 problems. FINDINGS.md gives the context for each claim.

## How to read the ledger

- Label: one term of the package's evidence vocabulary. A claim is labelled fresh reproduced only when a sealed rerun rule compared its values and they matched. Claims whose rerun values were close but are not covered by a sealed rule keep actual local execution, and the rerun values are given beside them.
- Evidence: a file path, then `#/` and an RFC 6901 pointer into a JSON file (`~1` stands for `/`), or `#` and a heading of a Markdown file.
- Display values: the number strings a page may show for the claim, each rounded from the value the evidence points to and each present in the claim's text. Structural numbers such as step numbers go in `website/claims-allow.txt` at stage 15.
- Placement: where the claim is meant to appear. The site stage may move claims between disclosures, but C7 and C25, which compare the result with the paper, stay in methods and limits (`methods_and_limits_only` in `claims.json`).

## Rerun non-match and the comparison with the paper

- The clean rerun did not match on 3 of its 12 sealed rules. The claims that rest on those three items are C6, C14, C15 and C16 (`results/rerun-disposition.json`). Each of them says in its own text that the clean rerun did not match, and none is labelled fresh reproduced.
- C7 and C25 compare the result with the paper's stated expectation. They appear only under methods and limits, beside the differences in setup, and never as the headline.

## Statements no page or email may make

- That Whamm's code is slow on an optimizing tier. The control shows the opposite (C8).
- That the paper is wrong, or any headline that sets this result against it (C7, C25).
- That the wasmtime instr-coverage cell is lower, or anything resting on that label (C6).
- Any basic-blocks control ratio as a reproduced number (C16).
- That the results were reproduced on another machine, or independently replicated (C23, C31).
- Any compile-time number (S3), which is outside the validation scope.

## Claims

### C1 (locally frozen)

> When the same Whamm-instrumented WebAssembly module moves from an engine's baseline compiler to its optimizing compiler, does each inline monitor's cost shrink faster or slower than the program's own run time?

- Placement: site: first screen.
- Clean rerun: not applicable.
- Display values: none.
- Evidence: `PROTOCOL.md#Question`; `results/freeze.json#/files/PROTOCOL.md`.

### C2 (actual local execution)

> The study uses 24 PolyBench/C programs from the paper's artifact, each rewritten by Whamm with four inline monitors and timed on one Apple M4 Pro laptop under wasmtime 51.0.0 (Winch, then Cranelift) and V8 13.6 in Node 24.18.0 (Liftoff, then TurboFan). Only each program's execution is timed, not compilation.

- Placement: site: first screen, site: methods and limits.
- Clean rerun: not applicable.
- Display values: 24, 51.0.0, 13.6, 24.18.0.
- Evidence: `PROTOCOL.md#Engines and tiers`; `PROTOCOL.md#Timing`; `results/extension/analysis.json#/programs`; `results/extension/eval-time-1/plan.json`; `environment/inputs.lock.json`.

### C3 (fresh reproduced)

> In V8, moving the same modules from Liftoff to TurboFan cut the cost per unit of program time of the two global-counter monitors to 0.30 (icount) and 0.38 (imix) of its Liftoff value, and raised it for the two per-site monitors to 2.12 (hotness) and 2.24 (instr-coverage) times, over 23 of 24 programs.

- Placement: site: first screen, email.
- Clean rerun: matched: the same four labels, log K gaps at most 0.016.
- Display values: 0.30, 0.38, 2.12, 2.24, 23, 24.
- Evidence: `results/extension/analysis.json#/primary/cells/v8~1icount/K`; `results/extension/analysis.json#/primary/cells/v8~1imix/K`; `results/extension/analysis.json#/primary/cells/v8~1hotness/K`; `results/extension/analysis.json#/primary/cells/v8~1instr-coverage/K`; `results/extension/analysis.json#/primary/cells/v8~1icount/n`; `results/extension/analysis.json#/programs`; `results/extension-validation.json#/recomputed/primary_endpoint/v8~1hotness/K`; `results/rerun.json#/descriptive/primary/v8~1icount`; `results/rerun.json#/descriptive/primary/v8~1imix`; `results/rerun.json#/descriptive/primary/v8~1hotness`; `results/rerun.json#/descriptive/primary/v8~1instr-coverage`; `results/rerun.json#/rules/8`.

### C4 (fresh reproduced)

> The 95% intervals over programs are 0.27 to 0.33 (icount), 0.32 to 0.43 (imix), 1.94 to 2.31 (hotness) and 2.05 to 2.43 (instr-coverage), and in each of the four cells all 23 programs moved in the estimate's direction beyond run-to-run noise.

- Placement: site: first screen, site: evidence.
- Clean rerun: matched: the same labels, with 23 or 24 programs in the estimate's direction in every cell; the clean rerun's 95% intervals are 0.26 to 0.32 (icount), 0.33 to 0.44 (imix), 1.96 to 2.31 (hotness) and 2.07 to 2.45 (instr-coverage), and no sealed rule compares intervals.
- Display values: 95%, 0.27, 0.33, 0.32, 0.43, 1.94, 2.31, 2.05, 2.43, 23.
- Evidence: `results/extension/analysis.json#/primary/cells/v8~1icount/ci95`; `results/extension/analysis.json#/primary/cells/v8~1imix/ci95`; `results/extension/analysis.json#/primary/cells/v8~1hotness/ci95`; `results/extension/analysis.json#/primary/cells/v8~1instr-coverage/ci95`; `results/extension/analysis.json#/primary/cells/v8~1icount/discordant_lower`; `results/extension/analysis.json#/primary/cells/v8~1imix/discordant_lower`; `results/extension/analysis.json#/primary/cells/v8~1hotness/discordant_higher`; `results/extension/analysis.json#/primary/cells/v8~1instr-coverage/discordant_higher`; `results/extension-validation.json#/checks`; `results/rerun.json#/descriptive/primary`.

### C5 (fresh reproduced)

> In wasmtime, from Winch to Cranelift, the cost share fell to 0.45 (0.35 to 0.56) for icount and rose to 1.53 (1.20 to 1.87) for imix, over 23 programs. hotness, at 0.84 (0.70 to 1.00), is inconclusive: of the 21 programs that moved beyond noise, 13 moved lower and 8 higher (sign test p 0.38), below the floor the protocol set for a directional label.

- Placement: site: extension, site: evidence.
- Clean rerun: matched: labels unchanged, log K gaps 0.037, 0.039 and 0.033; the clean rerun's 95% intervals are 0.37 to 0.57 (icount), 1.25 to 1.94 (imix) and 0.72 to 1.02 (hotness), with 14 programs lower and 9 higher for hotness, and no sealed rule compares intervals.
- Display values: 0.45, 0.35, 0.56, 1.53, 1.20, 1.87, 23, 0.84, 0.70, 1.00, 21, 13, 8, 0.38.
- Evidence: `results/extension/analysis.json#/primary/cells/wasmtime~1icount/K`; `results/extension/analysis.json#/primary/cells/wasmtime~1icount/ci95`; `results/extension/analysis.json#/primary/cells/wasmtime~1imix/K`; `results/extension/analysis.json#/primary/cells/wasmtime~1imix/ci95`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/K`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/ci95`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/discordant_lower`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/discordant_higher`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/sign_test_p`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/label`; `results/rerun.json#/descriptive/primary/wasmtime~1hotness`; `results/rerun.json#/descriptive/primary/wasmtime~1icount`; `results/rerun.json#/descriptive/primary/wasmtime~1imix`.

### C6 (actual local execution; affected by the rerun non-match)

> The wasmtime instr-coverage label is not robust. The first run gave 0.74 (0.59 to 0.90) over 23 programs, labelled lower with 15 programs lower and 5 higher (sign test p 0.041). The clean rerun did not match: 0.76 (0.61 to 0.92) over 24 programs with 15 lower and 7 higher (p 0.13), which is inconclusive under the same floor. No conclusion rests on this label.

- Placement: site: extension, site: reproduction.
- Clean rerun: did not match.
- Display values: 0.74, 0.59, 0.90, 23, 15, 5, 0.041, 0.76, 0.61, 0.92, 24, 7, 0.13.
- Evidence: `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/K`; `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/ci95`; `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/discordant_lower`; `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/discordant_higher`; `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/sign_test_p`; `results/extension/analysis.json#/primary/cells/wasmtime~1instr-coverage/label`; `results/rerun.json#/differences/8`; `results/rerun-1/analysis.json#/primary/cells/wasmtime~1instr-coverage/label`; `results/rerun-disposition.json#/affected_claims`.

### C7 (fresh reproduced; methods and limits only)

> Under the decision rule fixed before the runs, V8's result is the one the state-traffic account predicts, with both per-site monitors higher, and wasmtime's is mixed. The code-quality account, which needs all four monitors lower in an engine, holds in neither engine in this setup.

- Placement: site: methods and limits (difference in setup).
- Clean rerun: matched: both readings unchanged.
- Display values: none.
- Evidence: `results/extension/analysis.json#/primary/engine_reading`; `results/rerun.json#/descriptive/engine_reading`; `PROTOCOL.md#Numerical target and decision rule`.

### C8 (fresh reproduced)

> The control is a minimal probe at Whamm's own sites and addresses (load, add 1, store). On both optimizing tiers Whamm's per-site probes cost what the minimal probe costs: the ratio of absolute overheads is 1.00 for hotness on Cranelift and on TurboFan, and 0.98 and 1.00 for instr-coverage, with every 95% interval inside 0.93 to 1.01, over 23 programs.

- Placement: site: first screen, email.
- Clean rerun: matched: log G gaps at most 0.015 for these four values; the clean rerun's 95% intervals all lie inside 0.98 to 1.02, with 24 programs each, and no sealed rule compares intervals.
- Display values: 1, 1.00, 0.98, 95%, 0.93, 1.01, 23.
- Evidence: `results/extension/analysis.json#/m3/G/hotness~1cranelift/G`; `results/extension/analysis.json#/m3/G/hotness~1turbofan/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1cranelift/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1turbofan/G`; `results/extension/analysis.json#/m3/G/hotness~1cranelift/ci95`; `results/extension/analysis.json#/m3/G/hotness~1turbofan/ci95`; `results/extension/analysis.json#/m3/G/instr-coverage~1cranelift/ci95`; `results/extension/analysis.json#/m3/G/instr-coverage~1turbofan/ci95`; `results/extension/analysis.json#/m3/G/hotness~1cranelift/n`; `results/extension-validation.json#/recomputed/m3_G`; `results/rerun.json#/descriptive/m3_log_G_gaps`.

### C9 (fresh reproduced)

> On the baseline tiers Whamm's probes cost more than the minimal probe: 1.61 times (hotness) and 2.25 times (instr-coverage) its absolute overhead on Winch and 1.015 and 1.021 times on Liftoff, over 24 programs, each with a Holm-adjusted p below 0.05.

- Placement: site: extension.
- Clean rerun: matched: log G gaps 0.004, 0.028, 0.005 and 0.002.
- Display values: 1.61, 2.25, 1.015, 1.021, 24, 0.05.
- Evidence: `results/extension/analysis.json#/m3/G/hotness~1winch/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1winch/G`; `results/extension/analysis.json#/m3/G/hotness~1liftoff/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1liftoff/G`; `results/extension/analysis.json#/m3/G/hotness~1winch/p_dir_holm`; `results/extension/analysis.json#/m3/G/instr-coverage~1winch/p_dir_holm`; `results/extension/analysis.json#/m3/G/hotness~1liftoff/p_dir_holm`; `results/extension/analysis.json#/m3/G/instr-coverage~1liftoff/p_dir_holm`; `results/extension/analysis.json#/m3/G/hotness~1winch/n`; `results/rerun.json#/descriptive/m3_log_G_gaps`.

### C10 (fresh reproduced)

> By the rule fixed before the runs, all four engine and monitor pairs point to Whamm's emitter, which passes each record address through a local, as the next thing to change; on Liftoff the excess over the minimal probe is only 1.5% and 2.1% (G 1.015 and 1.021).

- Placement: site: extension, site: application.
- Clean rerun: matched: readings unchanged.
- Display values: 1.5%, 2.1%, 1.015, 1.021.
- Evidence: `results/extension/analysis.json#/m3/readings`; `results/extension/analysis.json#/m3/G/hotness~1liftoff/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1liftoff/G`; `results/rerun.json#/descriptive/m3_readings_changed`; `PROTOCOL.md#Secondary measures`; `IDEAS.md#Candidates`.

### C11 (actual local execution)

> With Whamm's local round trip removed, the minimal probe's cost share is higher on the optimizing tier in both engines: 1.34 (hotness) and 1.69 (instr-coverage) in wasmtime and 2.14 and 2.29 in V8, over 23 programs. Whamm's own value over the minimal probe's is 0.63 (0.59 to 0.67) and 0.44 (0.41 to 0.47) in wasmtime and 0.99 (0.98 to 1.00) and 0.98 (0.96 to 0.99) in V8.

- Placement: site: extension.
- Clean rerun: not compared under a sealed rule; the clean rerun gave 1.39, 1.78, 2.14 and 2.29, and ratios of 0.62, 0.43, 0.99 and 0.98.
- Note: The four minimal-probe values are descriptive and carry no interval.
- Display values: 1.34, 1.69, 2.14, 2.29, 23, 0.63, 0.59, 0.67, 0.44, 0.41, 0.47, 0.99, 0.98, 1.00, 0.96.
- Evidence: `results/extension/analysis.json#/m3/tier_scaling/wasmtime~1hotness`; `results/extension/analysis.json#/m3/tier_scaling/wasmtime~1instr-coverage`; `results/extension/analysis.json#/m3/tier_scaling/v8~1hotness`; `results/extension/analysis.json#/m3/tier_scaling/v8~1instr-coverage`; `results/rerun-1/analysis.json#/m3/tier_scaling`.

### C12 (authored diagnostic)

> An authored diagnostic, computed after the results were seen, splits K into its two factors: TurboFan ran the uninstrumented programs 2.24 times as fast as Liftoff (geometric mean, 23 programs) and cut the absolute overhead of icount and imix to 0.13 and 0.17 of its Liftoff value, but left the per-site monitors' absolute overhead almost unchanged, at 0.95 (hotness) and 1.00 (instr-coverage).

- Placement: site: extension.
- Clean rerun: the same diagnostic on the clean rerun's cells gives 2.25, 0.13, 0.17, 0.95 and 1.00.
- Display values: 2.24, 23, 0.13, 0.17, 0.95, 1.00.
- Evidence: `results/diagnostics/absolute-overhead-first-run.json#/engines/v8/program_speedup_all_usable`; `results/diagnostics/absolute-overhead-first-run.json#/engines/v8/keys/icount/abs_overhead_ratio/gm`; `results/diagnostics/absolute-overhead-first-run.json#/engines/v8/keys/imix/abs_overhead_ratio/gm`; `results/diagnostics/absolute-overhead-first-run.json#/engines/v8/keys/hotness/abs_overhead_ratio/gm`; `results/diagnostics/absolute-overhead-first-run.json#/engines/v8/keys/instr-coverage/abs_overhead_ratio/gm`; `results/diagnostics/absolute-overhead-first-run.json#/check`; `results/diagnostics/absolute-overhead-rerun-1.json#/engines/v8`; `scripts/diag_absolute_overhead.py`.

### C13 (authored diagnostic)

> In wasmtime, Cranelift ran the uninstrumented programs 2.74 times as fast as Winch and cut every primary monitor's absolute overhead in all 23 programs, to between 0.17 (icount) and 0.56 (imix) of its Winch value.

- Placement: site: extension.
- Clean rerun: the same diagnostic on the clean rerun's cells gives 2.82, with every primary monitor's absolute overhead lower in all 24 programs.
- Display values: 2.74, 23, 0.17, 0.56.
- Evidence: `results/diagnostics/absolute-overhead-first-run.json#/engines/wasmtime/program_speedup_all_usable`; `results/diagnostics/absolute-overhead-first-run.json#/engines/wasmtime/keys/icount`; `results/diagnostics/absolute-overhead-first-run.json#/engines/wasmtime/keys/imix`; `results/diagnostics/absolute-overhead-first-run.json#/engines/wasmtime/keys/hotness/programs_abs_overhead_fell`; `results/diagnostics/absolute-overhead-first-run.json#/engines/wasmtime/keys/instr-coverage/programs_abs_overhead_fell`; `results/diagnostics/absolute-overhead-rerun-1.json#/engines/wasmtime`.

### C14 (actual local execution; affected by the rerun non-match)

> Every instrumented and control module ran correctly on all four tiers: 216 of 216 monitor pairs, 72 of 72 minimal-probe pairs and 24 of 24 dense-layout controls passed, with reports identical across tiers and final program memory equal to the uninstrumented run's. The clean rerun matched every correctness flag but did not match on 8 of 3,264 report and stdout hashes, all for symm with instr-coverage.

- Placement: site: reproduction, site: evidence.
- Clean rerun: did not match on 8 of 3,264 report hashes; every correctness flag matched.
- Display values: 216, 72, 24, 8, 3,264.
- Evidence: `results/extension/correct.json#/counts`; `results/extension/correct.json#/passed`; `results/extension-validation.json#/recomputed/correctness`; `results/rerun.json#/rules/3`; `results/rerun.json#/rules/5`; `results/rerun.json#/differences/0`.

### C15 (authored diagnostic; affected by the rerun non-match)

> One Whamm build was not deterministic: for symm with instr-coverage, 1 of 5 builds of the report module dropped 3 of 10,176 probe sites, and the first run used that build, so its printed report counts 3 fewer sites than the timed module executes. The clean rerun's report module had all 10,176 sites, and its reports did not match the first run's on any tier; the timed modules are byte-identical in both runs.

- Placement: site: reproduction, site: methods and limits.
- Clean rerun: did not match.
- Display values: 1, 5, 3, 10,176.
- Evidence: `AMENDMENT-1.md#Cause`; `results/extension/controls-eval.json`; `results/extension/amendment-1/build-check.json`; `results/rerun.json#/descriptive/build_checks/symm_instr_coverage`; `results/rerun.json#/differences/4`; `results/rerun-1/report-check.json#/all_reproduced`; `results/rerun.json#/rules/1`; `results/rerun.json#/rules/2`.

### C16 (clean rerun; affected by the rerun non-match)

> A clean rerun on the same laptop, from a fresh copy of the sealed files and a new environment, matched 9 of its 12 sealed rules and did not match 3: the wasmtime instr-coverage label, the symm instr-coverage reports, and the descriptive basic-blocks control ratio on Winch (1.58 against 2.00) and Liftoff (1.56 against 1.78). The non-match is reported as found, and the rerun was not repeated.

- Placement: site: reproduction.
- Clean rerun: did not match.
- Display values: 9, 12, 3, 1.58, 2.00, 1.56, 1.78.
- Evidence: `results/rerun.json#/matched`; `results/rerun.json#/rules`; `results/rerun.json#/differences/9`; `results/rerun.json#/differences/10`; `results/rerun-disposition.json#/disposition`.

### C17 (clean rerun)

> The rerun reproduced every timed module, memory hash and correctness flag exactly, 7 of the 8 labels, all 8 K values within 0.10 in log terms (largest gap 0.039), the 8 tested control ratios within 0.028, and all 52 geometric-mean relative overheads within a factor of 1.10 (largest 1.032).

- Placement: site: reproduction.
- Clean rerun: matched (these rules).
- Display values: 7, 8, 0.10, 0.039, 0.028, 52, 1.10, 1.032.
- Evidence: `results/rerun.json#/rules/1`; `results/rerun.json#/rules/2`; `results/rerun.json#/rules/4`; `results/rerun.json#/rules/5`; `results/rerun.json#/rules/7`; `results/rerun.json#/rules/8`; `results/rerun.json#/rules/11`; `results/rerun.json#/descriptive/primary`; `results/rerun.json#/descriptive/m3_log_G_gaps`; `results/rerun.json#/descriptive/relative_overhead_factors`.

### C18 (actual local execution)

> A static count on one development program, gesummv, found that from Winch to Cranelift the per-site probes lose 10.28 (hotness) and 7.57 (instr-coverage) machine instructions each, and the global counters 0.95 (icount) and 0.80 (imix).

- Placement: site: extension.
- Clean rerun: not part of the rerun.
- Note: Development slice, design data measured before the seal; each value is the Winch count minus the Cranelift count per probe.
- Display values: 10.28, 7.57, 0.95, 0.80.
- Evidence: `results/dev/m2-codesize-gesummv.json#/per_probe/hotness`; `results/dev/m2-codesize-gesummv.json#/per_probe/instr-coverage`; `results/dev/m2-codesize-gesummv.json#/per_probe/icount`; `results/dev/m2-codesize-gesummv.json#/per_probe/imix`; `PROTOCOL.md#Secondary measures`.

### C19 (actual local execution)

> Over the 23 programs usable in all four cells, the per-site monitors' k divided by the global counters', averaged in log terms, is 0.945 (0.909 to 0.994) in wasmtime and 6.46 (6.01 to 7.04) in V8, both with Holm-adjusted p below 0.05. These are the signs the static instruction counts predicted for the code-quality account, but the wasmtime contrast is small, and the V8 prediction is weak because its counts are whole-module differences.

- Placement: site: extension.
- Clean rerun: not compared under a sealed rule; the clean rerun gave 0.940 and 6.51.
- Display values: 23, 0.945, 0.909, 0.994, 6.46, 6.01, 7.04, 0.05.
- Evidence: `results/extension/analysis.json#/m1/wasmtime`; `results/extension/analysis.json#/m1/v8`; `results/extension/analysis.json#/m1/m2_prediction`; `results/extension-validation.json#/recomputed/m1_ratio_per_site_over_global`; `results/rerun.json#/descriptive/m1`.

### C20 (fresh reproduced)

> The control rewrites each of Whamm's per-site probes into the minimal form at the same record address, keeps every site and count, and drops only Whamm's round trip of the address through a local; its final probe memory equalled Whamm's byte for byte in 72 of 72 program and monitor pairs.

- Placement: site: first screen, site: methods and limits.
- Clean rerun: matched: every memory hash and probe-memory dump identical.
- Display values: 72.
- Evidence: `PROTOCOL.md#Control`; `results/extension/correct.json#/counts/control_pairs_ok`; `results/extension/correct.json#/programs/symm/controls/instr-coverage/probe_memory_identical_to_whamm`; `results/extension-validation.json#/recomputed/correctness`; `results/rerun.json#/rules/4`.

### C21 (actual local execution)

> On 5 development programs, the order of 7 monitors by execution-only overhead on Winch matched the order in the authors' released Wizard JIT measurements (Spearman 0.964, with cache-sim the most expensive and basic-blocks and branches the cheapest), within a tolerance written before those runs. The paper's own figures need Wizard and Pin on x86-64 Linux and were not reproduced.

- Placement: site: reproduction.
- Clean rerun: not part of the rerun.
- Display values: 5, 7, 0.964.
- Evidence: `results/baseline/baseline-verdict.json#/timing_A/winch/fidelity/spearman`; `results/baseline/baseline-verdict.json#/timing_A/winch/checks`; `results/baseline/baseline-verdict.json#/verdict_within_tolerance`; `results/baseline/fidelity-prestated.json`; `BASELINE_FIDELITY.md#Verdict`.

### C22 (released-output replay)

> In the authors' released means for 29 programs, moving from Wizard's interpreter to its JIT roughly doubled Whamm's relative overhead for the global counters (icount 2.26, imix 1.91) and lowered it or left it flat for the per-site records (hotness 0.67, instr-coverage 0.59, basic-blocks 1.05).

- Placement: site: reproduction.
- Clean rerun: not part of the rerun.
- Note: Each value is Whamm's geometric-mean relative overhead on the Wizard JIT over the same on the Wizard interpreter.
- Display values: 29, 2.26, 1.91, 0.67, 0.59, 1.05.
- Evidence: `results/released-replay/replay-2026-11-30.json#/monitors/icount/relative_overhead_whamm_jit-default/geomean`; `results/released-replay/replay-2026-11-30.json#/monitors/icount/relative_overhead_whamm_int-default/geomean`; `results/released-replay/replay-2026-11-30.json#/monitors/imix`; `results/released-replay/replay-2026-11-30.json#/monitors/hotness`; `results/released-replay/replay-2026-11-30.json#/monitors/instr-coverage`; `results/released-replay/replay-2026-11-30.json#/monitors/basic-blocks`; `results/released-replay/replay-2026-11-30.json#/benchmarks`.

### C23 (actual local execution)

> Every run, the clean rerun included, used one Apple M4 Pro laptop and the same pinned Node and Python binaries, so these results say nothing yet about another machine or about x86-64, where the paper's measurements were made.

- Placement: site: methods and limits.
- Clean rerun: not applicable.
- Display values: none.
- Evidence: `results/rerun.json#/environment`; `environment/README.md#Another machine`; `environment/inputs.lock.json`.

### C24 (actual local execution)

> jacobi-1d is out of all 8 cells of the first run: its uninstrumented runs took only 52 to 198 microseconds, and too few of its uninstrumented cells met the 5% spread limit on Cranelift (0 of 3) and TurboFan (1 of 3).

- Placement: site: methods and limits.
- Clean rerun: jacobi-1d was usable in 7 of the 8 cells of the clean rerun, within the sealed tolerance of 2 programs per cell.
- Note: The 52 to 198 microseconds are the medians of all 20 uninstrumented jacobi-1d cell files on the four tiers, retries included.
- Display values: 8, 52, 198, 5%, 0, 3, 1.
- Evidence: `results/extension/analysis.json#/primary/cells/v8~1hotness/excluded`; `results/extension/analysis.json#/primary/cells/wasmtime~1hotness/excluded`; `results/extension/eval-time-1/cells`; `results/extension-validation.json#/recomputed/quality`.

### C25 (actual local execution; methods and limits only)

> The paper's numbers for Whamm's rewriting target all come from Wizard's interpreter and single-pass compiler on x86-64 with whole-process timing, and its Section 5.2.4 expects monitor code to approach optimal speed under a more optimizing compiler. On aarch64 with execution-only timing, both optimizing tiers here ran Whamm's per-site code at the minimal probe's cost, but V8's optimizing tier did not lower the per-site monitors' share of run time.

- Placement: site: methods and limits (difference in setup).
- Clean rerun: matched for the values it rests on (G on the optimizing tiers, V8 per-site K).
- Display values: 5.2.4.
- Evidence: `GAP.md#Demonstrated`; `SOURCES.md#The paper`; `results/extension/analysis.json#/m3/G/hotness~1cranelift/G`; `results/extension/analysis.json#/m3/G/instr-coverage~1turbofan/G`; `results/extension/analysis.json#/primary/cells/v8~1hotness/K`; `results/extension/analysis.json#/primary/cells/v8~1instr-coverage/K`.

### C26 (actual local execution)

> For two other monitors, descriptive only, cache-sim's cost share changed by a factor of 0.81 (0.69 to 0.94) in wasmtime and 1.17 (1.07 to 1.27) in V8, and loop-tracer's by 0.98 and 1.12, over 23 programs.

- Placement: site: extension.
- Clean rerun: not compared under a sealed rule.
- Display values: 0.81, 0.69, 0.94, 1.17, 1.07, 1.27, 0.98, 1.12, 23.
- Evidence: `results/extension/analysis.json#/secondary/s1/wasmtime~1cache-sim`; `results/extension/analysis.json#/secondary/s1/v8~1cache-sim`; `results/extension/analysis.json#/secondary/s1/wasmtime~1loop-tracer`; `results/extension/analysis.json#/secondary/s1/v8~1loop-tracer`.

### C27 (locally frozen)

> K is the geometric mean over programs of k = (RO_opt - 1) / (RO_base - 1), where RO is the instrumented run time over the uninstrumented run time on the same tier. K below 1 means the optimizing tier cut the monitor's cost by more than the program's time; K above 1 means the program sped up more.

- Placement: site: first screen, site: methods and limits.
- Clean rerun: not applicable.
- Display values: 1.
- Evidence: `PROTOCOL.md#Primary endpoint`; `PROTOCOL.md#Timing`.

### C28 (locally frozen)

> A cell is labelled lower or higher only when a Holm-adjusted bootstrap test rejects K = 1 and at least 10 programs moved beyond run-to-run noise on the estimate's side, with a sign test p below 0.05; a tie needs an equivalence test inside 0.80 to 1.25; anything else is inconclusive.

- Placement: site: methods and limits.
- Clean rerun: not applicable.
- Display values: 1, 10, 0.05, 0.80, 1.25.
- Evidence: `PROTOCOL.md#Numerical target and decision rule`; `PROTOCOL.md#Discordant-pair floor`; `PROTOCOL.md#Equivalence margin for a tie`.

### C29 (fresh reproduced)

> With Whamm's hotness monitor, a program took 5.03 times as long as without it under Liftoff and 9.36 times as long under TurboFan (geometric means over 24 and 23 programs); with icount, it took 44.97 and 14.07 times as long.

- Placement: site: first screen.
- Clean rerun: matched: factors 1.006, 1.024, 1.003 and 1.004.
- Note: The program counts come from an authored diagnostic that recomputes the stored geometric means exactly.
- Display values: 5.03, 9.36, 24, 23, 44.97, 14.07.
- Evidence: `results/extension/analysis.json#/secondary/s1/liftoff~1relative-overhead/hotness`; `results/extension/analysis.json#/secondary/s1/turbofan~1relative-overhead/hotness`; `results/extension/analysis.json#/secondary/s1/liftoff~1relative-overhead/icount`; `results/extension/analysis.json#/secondary/s1/turbofan~1relative-overhead/icount`; `results/diagnostics/relative-overhead-n-first-run.json#/tiers/liftoff/hotness/n`; `results/diagnostics/relative-overhead-n-first-run.json#/tiers/turbofan/hotness/n`; `results/diagnostics/relative-overhead-n-first-run.json#/check`; `results/rerun.json#/descriptive/relative_overhead_factors/liftoff~1hotness`; `results/rerun.json#/descriptive/relative_overhead_factors/turbofan~1hotness`; `results/rerun.json#/descriptive/relative_overhead_factors/liftoff~1icount`; `results/rerun.json#/descriptive/relative_overhead_factors/turbofan~1icount`.

### C30 (actual local execution)

> By thirds of the cohort ranked by run length (7 or 8 programs each, descriptive), V8 keeps every cell's direction in all three thirds, while in wasmtime K grows with program length in all four cells, for example hotness 0.66, 0.85 and 1.02.

- Placement: site: extension.
- Clean rerun: not compared under a sealed rule.
- Display values: 7, 8, 0.66, 0.85, 1.02.
- Evidence: `results/extension/analysis.json#/secondary/s6`; `results/extension/analysis.json#/secondary/s6_thirds`.

### C31 (separately implemented local validation)

> A separately written validator recomputed the analysis from the raw cell files with 0 differences in deterministic values and rejected 15 of 15 planted corruptions; it was written in a separate context by an author who had read the run summary, so it is not independent replication.

- Placement: site: reproduction, site: evidence.
- Clean rerun: not applicable.
- Display values: 0, 15.
- Evidence: `results/extension-validation.json#/passed`; `results/extension-validation.json#/checks`; `results/extension-validation.json#/corruption_tests`; `results/extension-validation.json#/independence`.

### C32 (locally frozen)

> The 24 evaluation programs were fixed by their positions in the artifact's sorted program list before any of them was instrumented, and the protocol and analysis code were sealed by hash before the first evaluation run.

- Placement: site: methods and limits.
- Clean rerun: not applicable.
- Display values: 24.
- Evidence: `PROTOCOL.md#Evaluation cohort`; `results/freeze.json`; `results/exposure-ledger.md`.

### C33 (actual local execution)

> The three sealed runs had 1,248, 2,016 and 1,536 cells and 5,768.4 s of cell time with no failed attempt; 41 timing cells needed their one retry and 10 stayed noisy, none of them a primary-monitor cell.

- Placement: site: methods and limits.
- Clean rerun: not compared: run times and retry counts are excluded fields.
- Display values: 1,248, 2,016, 1,536, 5,768.4, 41, 10.
- Evidence: `results/extension/eval-correct-1/summary.json#/cells`; `results/extension/eval-memory-1/summary.json#/cells`; `results/extension/eval-time-1/summary.json#/cells`; `results/extension/eval-time-1/summary.json#/retries`; `results/extension/correct.json#/cell_seconds`; `results/extension/analysis.json#/failure_conditions/cell_seconds`; `results/extension/analysis.json#/quality`.

### C34 (actual local execution)

> The minimal probe with Whamm's 32-byte records costs 1.16 and 1.08 times the absolute overhead of the same probe with dense 4-byte counters on Winch and Liftoff, and 1.41 and 1.32 times on Cranelift and TurboFan, over 23 or 24 programs (descriptive).

- Placement: site: extension.
- Clean rerun: not compared under a sealed rule; the clean rerun gave 1.17, 1.09, 1.41 and 1.32.
- Display values: 1.16, 1.08, 1.41, 1.32, 23, 24.
- Evidence: `results/extension/analysis.json#/secondary/s2`; `results/extension-validation.json#/recomputed/s2_L`; `results/rerun-1/analysis.json#/secondary/s2`.

### C35 (actual local execution)

> The four sensitivity analyses fixed in the protocol (a t test, the mean of runs instead of the median, dropping programs whose uninstrumented times differ by more than a factor of 1.10, and leaving one program out) keep all 8 estimates on the same side of 1.

- Placement: site: methods and limits.
- Clean rerun: not compared under a sealed rule.
- Display values: 1.10, 8, 1.
- Evidence: `results/extension/analysis.json#/sensitivity`; `PROTOCOL.md#Sensitivity analyses`.

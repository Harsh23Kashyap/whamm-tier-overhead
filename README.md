# Whamm's inline monitors on baseline and optimizing WebAssembly compilers

Live site: https://harsh23kashyap.github.io/whamm-tier-overhead/

An independent study of E. Gilbert, M. Schneider, Z. An, S. Thalanki, W. Bowman, A. Y. Bai, B. L. Titzer and H. Miller, "Debugging WebAssembly? Put Some Whamm on It!", PACMPL 9 (OOPSLA2), Article 346, 2025, https://doi.org/10.1145/3763124.

Whamm turns a monitor, such as an instruction counter or a coverage recorder, into probes that it writes into the program's own WebAssembly module, so the rewritten module runs on any engine. The paper measured those rewritten modules on Wizard's interpreter and its single-pass JIT. This study keeps Whamm's output for 24 PolyBench/C programs and changes only the compiler: each module runs on the baseline compiler and on the optimizing compiler of wasmtime and of V8, and a control module puts a minimal probe at each of Whamm's per-site probes. The `website/` folder holds a site that replays the saved timings program by program.

Claim ids (C1 to C35) refer to `claims.json`. `CLAIMS.md` lists every claim with its evidence, and `FINDINGS.md` gives the full results.

## Question and measure

The study asks one question (C1, locally frozen). When the same Whamm-instrumented WebAssembly module moves from an engine's baseline compiler to its optimizing compiler, does each inline monitor's cost shrink faster or slower than the program's own run time?

The protocol fixed the measure and the labels before the runs (C27 and C28, locally frozen). For each program, k = (RO_opt - 1) / (RO_base - 1), where RO is the instrumented run time over the uninstrumented run time on the same tier. K is the geometric mean of k over programs. K below 1 means the optimizing tier cut the monitor's cost by more than the program's time, and K above 1 means the program sped up more. A cell is labelled lower or higher only when a Holm-adjusted bootstrap test rejects K = 1 and at least 10 programs moved beyond run-to-run noise on the estimate's side, with a sign test p below 0.05. A tie needs an equivalence test inside 0.80 to 1.25, and anything else is inconclusive.

The study uses 24 PolyBench/C programs from the paper's artifact, each rewritten by Whamm with four inline monitors and timed on one Apple M4 Pro laptop under wasmtime 51.0.0 (Winch, then Cranelift) and V8 13.6 in Node 24.18.0 (Liftoff, then TurboFan). Only each program's execution is timed, not compilation (C2, actual local execution). icount and imix count in Wasm globals; hotness and instr-coverage write one record per probe site in a separate memory.

## Result

### V8, Liftoff to TurboFan

Moving the same modules from Liftoff to TurboFan cut the cost per unit of program time of the two global-counter monitors to 0.30 (icount) and 0.38 (imix) of its Liftoff value, and raised it for the two per-site monitors to 2.12 (hotness) and 2.24 (instr-coverage) times, over 23 of 24 programs. The 95% intervals over programs are 0.27 to 0.33, 0.32 to 0.43, 1.94 to 2.31 and 2.05 to 2.43, and in each of the four cells all 23 programs moved in the estimate's direction beyond run-to-run noise (C3 and C4, fresh reproduced).

### wasmtime, Winch to Cranelift

The cost share fell to 0.45 (0.35 to 0.56) for icount and rose to 1.53 (1.20 to 1.87) for imix, over 23 programs. hotness, at 0.84 (0.70 to 1.00), is inconclusive: of the 21 programs that moved beyond noise, 13 moved lower and 8 higher (sign test p 0.38), below the floor the protocol set for a directional label (C5, fresh reproduced).

The wasmtime instr-coverage label is not robust. The first run gave 0.74 (0.59 to 0.90) over 23 programs, labelled lower with 15 programs lower and 5 higher (sign test p 0.041). The clean rerun did not match: 0.76 (0.61 to 0.92) over 24 programs with 15 lower and 7 higher (p 0.13), which is inconclusive under the same floor. No conclusion rests on this label (C6, actual local execution).

### The control

The control is a minimal probe at Whamm's own sites and addresses (load, add 1, store). On both optimizing tiers Whamm's per-site probes cost what the minimal probe costs: the ratio of absolute overheads is 1.00 for hotness on Cranelift and on TurboFan, and 0.98 and 1.00 for instr-coverage, with every 95% interval inside 0.93 to 1.01, over 23 programs. On the baseline tiers Whamm's probes cost more than the minimal probe: 1.61 times (hotness) and 2.25 times (instr-coverage) its absolute overhead on Winch and 1.015 and 1.021 times on Liftoff, over 24 programs, each with a Holm-adjusted p below 0.05 (C8 and C9, fresh reproduced).

In run time, with Whamm's hotness monitor a program took 5.03 times as long as without it under Liftoff and 9.36 times as long under TurboFan (geometric means over 24 and 23 programs); with icount, it took 44.97 and 14.07 times as long (C29, fresh reproduced).

## What was reproduced, extended and built

### Reproduced

- On 5 development programs, the order of 7 monitors by execution-only overhead on Winch matched the order in the authors' released Wizard JIT measurements (Spearman 0.964, with cache-sim the most expensive and basic-blocks and branches the cheapest), within a tolerance written before those runs (C21, actual local execution).
- The authors' released means for 29 programs, re-scored here: moving from Wizard's interpreter to its JIT roughly doubled Whamm's relative overhead for the global counters (icount 2.26, imix 1.91) and lowered it or left it flat for the per-site records (hotness 0.67, instr-coverage 0.59, basic-blocks 1.05) (C22, released-output replay).
- The paper's own figures were not reproduced, because they need Wizard and Pin on x86-64 Linux (C21).

### Extended and measured

- The eight cells above, two engines by four primary monitors, under a protocol and analysis sealed by hash before the first evaluation run. The 24 evaluation programs were fixed by their positions in the artifact's sorted program list before any of them was instrumented (C32).
- The minimal-probe control. Its final probe memory equalled Whamm's byte for byte in 72 of 72 program and monitor pairs (C20).
- A contrast between the per-site and the global monitors (C19), two more monitors and a record-layout control (C26, C34), the cohort by thirds of run length (C30) and four sensitivity analyses (C35).
- An authored diagnostic that splits K into the program's speedup and the change in the monitor's absolute overhead (C12, C13).

### The application

The site is a replay inspector. A visitor picks an engine, a monitor, the first run or the clean rerun, and any of the 24 programs, by clicking a lane or from the program table. The case sheet shows the saved timed runs, the uninstrumented time, RO, k and its noise envelope, a five-step replay of how k is computed, the first run beside the clean rerun, and Whamm's probe beside the minimal probe. Download case record saves a JSON record with the saved runs, the derived values, the package version, the data file's sha256 and the claim ids, and `website/tools/check_case_record.py` recomputes it. The page replays saved measurements; nothing runs in the browser.

## Validation and the clean rerun

- A separately written validator recomputed the analysis from the raw cell files with 0 differences in deterministic values and rejected 15 of 15 planted corruptions; it was written in a separate context by an author who had read the run summary, so it is not independent replication (C31, separately implemented local validation). Its record is `results/extension-validation.json`.
- A clean rerun on the same laptop, from a fresh copy of the sealed files and a new environment, matched 9 of its 12 sealed rules and did not match 3: the wasmtime instr-coverage label, the symm instr-coverage reports, and the descriptive basic-blocks control ratio on Winch (1.58 against 2.00) and Liftoff (1.56 against 1.78). The non-match is reported as found, and the rerun was not repeated (C16, clean rerun). The records are `results/rerun.json`, unchanged since it was written, and `results/rerun-disposition.json`.
- The rerun reproduced every timed module, memory hash and correctness flag exactly, 7 of the 8 labels, all 8 K values within 0.10 in log terms (largest gap 0.039), the 8 tested control ratios within 0.028, and all 52 geometric-mean relative overheads within a factor of 1.10 (largest 1.032) (C17, clean rerun).
- The claims that rest on the three non-matching items are C6, C14, C15 and C16. Each says that the clean rerun did not match, and none is labelled fresh reproduced.

## Methods and limits

### Difference in setup from the paper

The paper's numbers for Whamm's rewriting target all come from Wizard's interpreter and single-pass compiler on x86-64 with whole-process timing, and its Section 5.2.4 expects monitor code to approach optimal speed under a more optimizing compiler. On aarch64 with execution-only timing, both optimizing tiers here ran Whamm's per-site code at the minimal probe's cost, but V8's optimizing tier did not lower the per-site monitors' share of run time (C25, actual local execution).

Under the decision rule fixed before the runs, V8's result is the one the state-traffic account predicts, with both per-site monitors higher, and wasmtime's is mixed. The code-quality account, which needs all four monitors lower in an engine, holds in neither engine in this setup (C7, fresh reproduced).

The setups differ in four ways: the compilers (Winch to Cranelift and Liftoff to TurboFan inside each engine, where the paper measured Wizard and compared Whamm with Pin), the instruction set (aarch64, not x86-64), the timing (execution only, not whole processes) and the endpoint (K for four inline monitors; the sentence in Section 5.2.4 concerns icount, imix and cache-sim against Pin).

### Limits

- One machine (C23). Every run, the clean rerun included, used one Apple M4 Pro laptop and the same pinned Node and Python binaries, so these results say nothing yet about another machine or about x86-64, where the paper's measurements were made.
- Program length. Some uninstrumented runs are well under a millisecond (jacobi-1d: 52 to 198 microseconds), so the uninstrumented time is the least stable part of k. jacobi-1d is out of all 8 cells of the first run (C24), and the discordant-pair floor decided the two uncertain wasmtime labels.
- Execution only. Compilation, start-up and report flushing are outside every number, so nothing here describes whole-process overhead as the paper's Fig. 8 does.
- K is a share of run time, not a speed. The authored diagnostic (C12, C13) splits it, but it cannot separate the probes' own loads and stores from optimizations of the program that the probes prevent.
- Where the state lives. In every hotness and instr-coverage module built here, the probes load and store records in memory 2, a memory Whamm adds, while icount and imix update Wasm globals. The contrast between the two classes cannot tell per-site records apart from accesses to a non-default memory.
- The minimal probe is the aarch64 sequence of a load, an add and a store. Footnote 9 of the paper describes x86-64, where an optimizing compiler could fold a counter update into one instruction, and that case is untested.
- Other processes on the laptop were not stopped. The 1-minute load average during the timing runs ran from 4.01 to 15.92 in the first run and from 4.05 to 15.22 in the rerun.
- An inconclusive cell is not a tie. With 24 programs a tie could be shown with 80% power only in the V8 instr-coverage cell.
- Whamm at the artifact's commit `f7ffe1b10f68` has no licence file, so its binary, the modules it emits, the control modules and the captured reports are not published. The numbers here come from them.

## Run it

Paths are relative to this folder. The study ran on macOS arm64 with Python 3.14.6 and Node 24.18.0.

### Checks on the published files alone

None of these needs Whamm, the engines or any unpublished file, and each takes seconds:

```
# The seal: every file sealed in results/freeze.json still has its sha256
python3 -B -c "import sys; sys.path.insert(0, 'scripts'); import protocol_common as pc; print(pc.seal_problems() or 'seal intact')"

# Unit tests (47); a test whose tool is missing (the wasmtime package, the pinned wasm-tools or Node) is skipped and says why
python3 -m unittest discover -s tests

# The sealed analysis again, on the saved timing cells; the output equals results/extension/analysis.json byte for byte
python3 scripts/eval_analyze.py endpoints eval results/extension/eval-time-1 results/extension/correct.json /tmp/analysis.json
shasum -a 256 /tmp/analysis.json   # e6533f459a1853a19376ae3d476464c21b4a39d966ca1c88e0cfedcb21196fbe

# Every claim's evidence pointer and display values
python3 scripts/check_claim_evidence.py   # 35 claims, 0 problems
```

`scripts/README.md` lists the same check for the two authored diagnostics. The correctness summary also needs the probe-memory dumps, which are not published.

### Build and preview the site

```
cd website
npm ci
npm run build      # writes public/data.json from the validated results, then dist/
npm run check      # recomputes every per-program value from the raw cells and checks every number on the page
npm run preview    # serves dist/ on 127.0.0.1
```

`SITE_BASE` sets the path the host serves the site under, for example `SITE_BASE=/study/ npm run build`; without it the build works under any path. Both pages carry `noindex`. The site is locally QA checked. The 51 checks in `qa/qa-report.json` passed on 1 Dec 2026: three viewports, 200% and 250% text, keyboard focus, each control type in the inspector, loading and error states with Retry, blocked storage, reduced motion, playback paused on a hidden tab, dark and light schemes, the custom 404, axe-core, declared colour contrast, the export with its checker, and Lighthouse in a localhost lab (performance 96 and accessibility 100 on mobile, 100 and 100 on desktop). No screen-reader session or usability study was done.

### Repeat the runs

Repeating the measurements needs an Apple-silicon Mac, the setup in `environment/README.md` and about 1.6 hours of cell time for the three sealed runs, plus instrumentation and the control builds. Whamm is not distributed here: build it from https://github.com/ejrgilbert/whamm at commit `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b` with `environment/build_whamm.sh`, and fetch the artifact's programs and monitor scripts with `environment/fetch_artifact.sh`.

`environment/inputs.lock.json` pins every input by sha256: Whamm's binary, the artifact files, wasm-tools, the wasmtime library, and Node 24.18.0 and Python 3.14.6 by their absolute Homebrew paths. The runner refuses to start if any of them differs. With other binaries, follow the section "Another machine" in `environment/README.md`: write a dated `AMENDMENT-<n>.md` first, use copies of the runner, lock and seal under new names and new run directories, and label the timings exploratory.

The sealed commands are in the Commands section of `PROTOCOL.md`. The `prt heavy` wrapper there only queued heavy jobs on the laptop the study used; the command inside it is the run itself, for example `python3 scripts/eval_run.py eval-time <new run directory>`. Each script refuses to overwrite an existing output.

- Validator: `python3 validate/validate_extension.py --out <new file>` recomputes everything from the raw cells, logs, module files, report captures and memory dumps of a run. The last three are among the unpublished files, so it runs only next to a complete set of run outputs.
- Clean rerun: `python3 scripts/clean_rerun.py prepare <name>`, then `python3 scripts/clean_rerun.py run <name>`. `validate/compare_rerun.py` compares a rerun with the first run under the rerun tolerances of `PROTOCOL.md`; for a new rerun, give it new `--rerun`, `--out`, `--keep`, `--rerun-validation` and `--report-check` paths, since its defaults name the first rerun's files.

## Evidence labels

Each claim carries one of these labels.

- locally frozen: fixed in `PROTOCOL.md` and sealed by hash before the evaluation runs. The seal is local; nothing was pre-registered in public.
- actual local execution: computed from runs made on the laptop under the sealed protocol.
- separately implemented local validation: recomputed from the raw files by a validator written apart from the analysis, which imports none of its code.
- clean rerun: from the rerun in a fresh copy of the sealed files and a new environment, on the same laptop.
- fresh reproduced: a first-run value that the clean rerun matched within the tolerance fixed in the protocol.
- authored diagnostic: an analysis written after the results were seen, which no separate validator has checked.
- released-output replay: the authors' released results, re-scored here.
- locally QA checked: the site's checks in `qa/`, run on a local server.

## Layout

- `PROTOCOL.md` (sealed protocol), `AMENDMENT-1.md` (the one amendment), `FINDINGS.md`, `CLAIMS.md`, `claims.json` and `SUBSTANCE.md` (the results and the claim ledger).
- `SELECTION.md`, `SOURCES.md`, `READ_COVERAGE.json`, `GAP.md`, `IDEAS.md`, `FEASIBILITY.md` and `BASELINE_FIDELITY.md`: how the paper was chosen and read, the gap, the hypothesis, the setup and the baseline check, written before the evaluation runs.
- `environment/`: pinned tools, lockfiles and setup. `scripts/`: the study's code. `tests/`: unit tests. `validate/`: the validator and the rerun comparison. `src/`: no code (see its README).
- `results/`: every first output kept, with receipts: the baseline, the development slice, the evaluation runs, the validation, the clean rerun and the diagnostics.
- `website/`: the site's source and its build in `website/dist/`. `qa/`: the QA report, screenshots, axe and Lighthouse summaries.

## Licences and credits

- This study's code and text are under the MIT License (`LICENSE`).
- The paper is CC BY 4.0. `FINDINGS.md` quotes two sentences of its Section 5.2.4 with attribution, and none of its figures is reproduced or redrawn.
- The artifact (https://github.com/ejrgilbert/oopsla2025-whamm-artifact, commit `e393f5eb6d82`) is Apache-2.0. Its PolyBench/C programs come under the Ohio State University terms of PolyBench/C; they are named and hashed here and not redistributed.
- Whamm at commit `f7ffe1b10f68` has no licence file, so nothing built from it is published.
- Tools, fonts, icons and design guidance: `THIRD_PARTY_NOTICES.md`. Data and its licences: `DATA_AND_LICENSES.md`.

Built by Harsh Kashyap.

An independent study of "Debugging WebAssembly? Put Some Whamm on It!"; not affiliated with or endorsed by its authors.

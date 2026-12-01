# Feasibility

Checked on 30 Nov 2026 on an Apple M4 Pro (14 cores, 48 GB RAM) under macOS 26.7.3 (Darwin 25.6.0, arm64), with 27 GB of free disk at the start. Every command below was run here unless it is listed under Unrun. Setup on a fresh machine is in `environment/README.md`.

## Verdict

The study can run on this machine. Whamm at the artifact's commit builds with stable Rust, instruments the 5 development programs with all 10 monitor scripts, and the output modules run with byte-identical reports on wasmtime's Winch and Cranelift and V8's Liftoff and TurboFan (90 instrumented modules and the 5 original programs) and on wasmtime's Pulley interpreter (30 instrumented modules and 3 originals). Both in-process timers work, and the baseline on the development slice is within its stated tolerance (BASELINE_FIDELITY.md). The paper's own setting cannot run here: Wizard's interpreter and JIT and the Pin tools need x86-64 Linux, so Fig. 8's numbers are compared by order and level, not reproduced.

## Tools

| Tool | Version | Source | sha256 | Used for |
|---|---|---|---|---|
| wasmtime CLI | 51.0.0 (32656dc48 2026-11-20) | GitHub release `wasmtime-v51.0.0-aarch64-macos.tar.xz` | archive `61dd882b44bcf854b301518781f407b9f6db4c6bd157a55f8f44b1f1357f93dc`, binary `e14e404d8238ae24edad2955ea3cf978537fa34427ec764762414975a9872917` | Whole-process runs (timing B), `objdump` of compiled modules |
| wasm-tools | 1.263.0 | GitHub release `wasm-tools-1.263.0-aarch64-macos.tar.gz` | archive `b568f04746a699c4068b8d751779b60b501cf2cab6d259a3bc973eb5eeb1f62b` | Validating and printing modules |
| wasmtime Python package | 51.0.0 wheel (`py3-none-macosx_11_0_arm64`) | PyPI, through `uv.lock` | wheel `ace48412f269c8f29eb9f160b5259c7895720f986f99a8e84a625bba2d457913`, bundled `_libwasmtime.dylib` `630a2ffb03cd3b07b9a7f0056b338c08d588e5afc4fdf91cee6ee61fd4a33aa7` | In-process timer for Winch, Cranelift and Pulley (`scripts/wt_time.py`) |
| Python | 3.14.6 | Homebrew | `4f00ea2ad53d62437a6a3946b73c73614a97e8accdc5b96dc095ea1a0d9c6a56` | Scripts and the virtual environment |
| uv | 0.11.31 | Homebrew | `848c4a4efb2eb1c4225ca9d149e363a2292a7d0fc604f25a72e99599b3942aab` | Locking and installing the Python environment |
| Node.js | 24.18.0, V8 13.6.233.17-node.50 | Homebrew `node@24` | `72c18e2eeda260f67a5b2b66e96fa9b5ad82864676ebb54925695d87120cae3f` | In-process timer for Liftoff and TurboFan (`scripts/v8_time.mjs`) |
| Rust | 1.97.1 (8bab26f4f 2026-07-14), minimal profile, targets aarch64-apple-darwin and wasm32-wasip1 | rustup into `../../cache/rustup` | `rustc` `210df6794001b73ec3d453878707fa1e0bdcb63c427024a6e6574bbe5615a4da`, `cargo` `7672ead309d505577c018fff2cafb3433601f073e38cbe87359ac1f7b944bbf5` | Building Whamm and its `whamm_core` library |
| Whamm | commit `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b` | github.com/ejrgilbert/whamm, clone in `private/` | binary `840591e31e00d145ddeaddd7f6fa27602f6d5a01dedb8d94c021df5e393a8f42` | Instrumenting the PolyBench binaries |

The wasmtime CLI and the Python package are the same release, so modules the Python engine serializes can be disassembled with the CLI's `objdump`. The Python wrapper only offers the strategies "auto" and "cranelift", so Winch is selected through the C API value `WASMTIME_STRATEGY_WINCH` (2). A two-memory test module compiled that way and disassembled with the CLI shows Winch's shadow stack in x28, which the Cranelift build does not use (`results/preflight/engine-check.json`).

## Install commands used

Run from the package folder (`<pkg>`); `<root>` is the folder that holds `projects/`, `toolkit/` and `cache/`.

```sh
python3 environment/fetch_tools.py --record results/preflight/fetch-tools.json
cd environment
UV_CACHE_DIR=<root>/cache/uv UV_PYTHON_DOWNLOADS=never uv lock --python /opt/homebrew/bin/python3.14
UV_CACHE_DIR=<root>/cache/uv UV_PYTHON_DOWNLOADS=never uv sync --frozen --no-build --python /opt/homebrew/bin/python3.14
npm_config_cache=<root>/cache/npm npm install --package-lock-only --ignore-scripts --no-audit --no-fund
cd ..
RUSTUP_HOME=<root>/cache/rustup CARGO_HOME=<root>/cache/cargo-home RUSTUP_AUTO_INSTALL=0 \
  python3 scripts/receipt.py results/receipts/rustup-install-1.97.1.json.gz --timeout 1800 -- \
  rustup toolchain install 1.97.1 --profile minimal --target wasm32-wasip1 --no-self-update
cd <root>/toolkit && python3 -m prt heavy -- python3 <pkg>/scripts/receipt.py <pkg>/results/receipts/whamm-build-f7ffe1b10f68.json.gz \
  --timeout 3000 -- sh <pkg>/environment/build_whamm.sh <pkg>/private/src-clone/whamm
```

The Rust install took 53.6 s and the Whamm build 56.8 s. Both exited 0, and their receipts are in `results/receipts/`.

## Lockfiles

- `environment/uv.lock`: wasmtime 51.0.0 for Python 3.14, wheels only (`no-build = true`).
- `environment/package-lock.json`: lockfile version 3 with no dependencies. The V8 timer uses only Node's built-in modules.
- `environment/whamm-f7ffe1b10f68.Cargo.lock` (107 packages) and `environment/whamm_core-f7ffe1b10f68.Cargo.lock` (16 packages). Whamm's commit ships no `Cargo.lock`, so these were resolved on 30 Nov 2026. wirm is held at 1.0.2 and wasmparser at 0.235.0 by Whamm's manifest, while `wat` resolved to 1.263.0, much newer than the July 2025 commit. `build_whamm.sh` accepts both files and then builds with `--locked`.
- `environment/tools.lock.json`: URLs and sha256 of the release binaries, the Rust toolchain version and targets.

## Pinned inputs

The artifact at commit `e393f5eb6d8292f9291b650c6c8094c987f09eda`: the 29 PolyBench/C binaries, the 10 Whamm monitor scripts, `whamm_core.wasm` (sha256 `d4f47fd078ed727c37b47eb0c06165d679919720b2f1fc18ed216e5f38d81c25`), `cache.wasm`, `tracer.wasm`, `sorted.txt` and both released CSVs. Every sha256 is in `READ_COVERAGE.json` (`inputs_sha256`) and SOURCES.md, and `scripts/instrument.py` and `scripts/released_dev_slice.py` refuse to run on a mismatch of the files they read. The instrumentation uses the artifact's prebuilt `whamm_core.wasm` through `--core-lib`, as `run-exp.py` does, not the copy this build produced (sha256 `d73d3b3a121976b0aa5309c944c113d74f9950856f2d57f579aade13632b4f69`).

## Isolation

- Third-party code that ran: the wasmtime and wasm-tools release binaries, the wasmtime wheel, Homebrew's Node, rustup's toolchain, and the Whamm build with its crates.io dependencies. `build.rs` of Whamm was read before the build. No `curl | sh`, no Docker, no install hooks for Python or npm.
- Whamm at `f7ffe1b10f68` has no license file, so the clone, the binary, the 100 modules it emitted and the captured reports stay in `private/`.
- Each timing or correctness cell runs under `sandbox-exec` with network access denied and an environment of only `PATH`, `HOME`, `LANG` and, for later runs, `PYTHONDONTWRITEBYTECODE`. `HOME` was a scratch folder in `private/` for the runs reported here and is `/var/empty` from now on. Guests get no preopened directories.
- Downloads went to the shared cache (`cache/` holds 653 MB of Rust toolchain, 79 MB of crates, the two release archives and the uv and npm caches). Nothing was written to `~/.rustup`, `~/.cargo` or `~/.npm`.

## Preflight

| Check | Result | Evidence |
|---|---|---|
| Release archives match their pinned sha256 | Pass, both | `results/preflight/fetch-tools.json` |
| Python wheel compiles and runs a two-memory module on Winch, Cranelift and Pulley | Pass, all three return the expected value; the Winch build uses the x28 shadow stack and is longer than the Cranelift build, so the strategy setting takes effect | `results/preflight/engine-check.json` (`scripts/preflight_engines.py`) |
| Node flags `--liftoff-only`, `--no-liftoff`, `--no-wasm-lazy-compilation`, `--print-wasm-code` | Present and effective: printed code names Liftoff or TurboFan as the compiler | `results/preflight/engine-check.json` |
| V8 interpreter | Not available: `--wasm-jitless` still compiles with Liftoff in this Node build, and under `--jitless` the `WebAssembly` object is not defined | `results/preflight/engine-check.json` |
| Whamm build at the artifact commit | Pass in 56.8 s with Rust 1.97.1; no fallback to `2710be78cbc0` was needed | `results/receipts/whamm-build-f7ffe1b10f68.json.gz` |
| Instrumentation of the dev slice | 100 of 100 modules (5 programs, 10 monitors, full and `--no-report`), 84.3 s in total | `results/preflight/instrument-dev.json` |
| Module structure | Instrumented modules keep the program's memory, add two memories and import printing functions from `whamm_core`. The second added memory scales with the per-site records (5 pages for hotness, 1 for icount), and call-graph also imports `whamm_core`'s memory | `wasm-tools print` on gesummv modules |
| Reports identical across tiers | 95 of 95 program and variant pairs: every full module's report is byte-identical on all tiers it ran on (4 tiers, plus Pulley for 3 programs and the 5 primary monitors), every `--no-report` module prints what the uninstrumented program prints (nothing), and every cell exits 0 | `results/preflight/correct-check.json` |
| Reports agree with each other | On all 5 programs, the icount total equals the sum of hotness counts and the sum of imix categories (5,582,740 to 2,327,994,313 executed instructions), and instr-coverage lists the same sites as hotness | `results/preflight/report-consistency-winch.json` |
| Run-to-run spread | Median coefficient of variation of the first 5 timed runs: 0.78% on Winch, 1.03% on Liftoff; 54 of 55 and 52 of 55 cells at or below 5% | `results/baseline/baseline-verdict.json` |
| Static code size per probe (M2, gesummv) | Measured on all four compiled tiers: Winch adds about 16.5 machine instructions per per-site counter increment, 10.4 per instr-coverage flag store and about 3 per global counter increment | `results/dev/m2-codesize-gesummv.json` |
| Discriminating power | The baseline order holds (P1), but the projected interval for the pooled K at 24 programs is too wide for the tie band in both engines (P2 fails), so the design must change before the seal; Pulley does not reproduce the released interpreter-to-JIT class order (P3, informative) | `results/dev/PLAN.md`, `results/dev/discriminating-power.json` |

## Cost

Cell time measured on the development slice: 237.9 s and 30.5 s for the two correctness runs, 685.5 s for timing A, 219.6 s for timing B (plus 222.6 s for its failed first attempt), 409.6 s and 53.5 s for the two discriminating-power runs, and 31.1 s for a test of the path-free driver: 1,890.1 s (31.5 minutes) in all. The uninstrumented programs run for 0.25 ms (gesummv on Cranelift) to 165 ms (lu on Winch) per execution, and the most expensive dev cell, cache-sim on lu under Winch, took 153 s for 11 runs.

## Limits found

- PolyBench was built without array dumps, so the programs print nothing. The correctness check therefore compares reports and exit codes, and cannot show that an instrumented program computes the same arrays.
- gesummv runs for 0.25 to 0.5 ms uninstrumented on the compiled tiers, which is where the noisiest cells are.
- Node is Homebrew's build rather than a downloaded binary; its version and sha256 are recorded.
- mem-access was instrumented but not timed (BASELINE_FIDELITY.md, Ours).
- The runs made before 21:20 on 30 Nov 2026 recorded absolute local paths, which include the account name, in their cell files, `plan.json`, receipts, `results/preflight/fetch-tools.json` and `results/preflight/instrument-dev.json`. These first outputs are kept as they are. The scripts now record package-relative paths (checked on a test run in `private/scratch/driver-test-relpaths/`), so later runs are clean, but a public copy of these early results needs the raw files left out or path-scrubbed copies made.

## Unrun

- The footnote-9 minimal-probe rewriter (mechanism check M3) is not written yet. It belongs to the protocol stage, together with its byte-identity test on the final probe memory.
- The handwritten Wirm monitors (S5) were not built.
- mem-access timing. Its 10 dev modules exist in `private/out/whamm/mem-access/`, but `scripts/dev_run.py` has no plan that lists `mem-access-noreport`, so timing it needs a new plan entry and then `python3 scripts/dev_run.py <plan> results/baseline/<new run dir>`.
- The evaluation cohort: nothing of the 24 programs has been instrumented or run.

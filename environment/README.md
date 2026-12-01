# Environment

Everything needed to rebuild the tools and timers on a fresh Apple-silicon Mac (macOS, arm64). Paths are relative to the package root. Downloads go to the shared cache two levels up (`../../cache`), never into the user's home configuration. No Docker, no paid service, no account.

## What is pinned where

| Item | Version | Pinned by |
|---|---|---|
| wasmtime CLI (compile, objdump, whole-process runs) | 51.0.0, aarch64-macos | `tools.lock.json` (URL and sha256 of the release tarball) |
| wasm-tools (validate, print) | 1.263.0, aarch64-macos | `tools.lock.json` |
| wasmtime Python package (in-process timer) | 51.0.0 wheel | `pyproject.toml`, `uv.lock` |
| Python | 3.14.6 (Homebrew) | `pyproject.toml` requires 3.14 |
| Node.js and V8 | 24.18.0, V8 13.6.233.17-node.50 (Homebrew `node@24`) | `package.json` engines field; `package-lock.json` has no dependencies |
| Rust toolchain for building Whamm | 1.97.1, minimal profile, targets aarch64-apple-darwin and wasm32-wasip1 | `tools.lock.json`; installed under `../../cache/rustup` |
| Whamm | commit `f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b` (the artifact's pin) | `build_whamm.sh` refuses any other commit; `whamm-f7ffe1b10f68.Cargo.lock` and `whamm_core-f7ffe1b10f68.Cargo.lock` |
| Artifact (monitor scripts, PolyBench binaries, libraries, released CSVs) | commit `e393f5eb6d8292f9291b650c6c8094c987f09eda` of github.com/ejrgilbert/oopsla2025-whamm-artifact | sha256 of every input in `../READ_COVERAGE.json` |

## Setup

```sh
# 1. Release binaries (checked against tools.lock.json before unpacking)
python3 environment/fetch_tools.py

# 2. Python environment, wheels only, uv cache in the shared cache
cd environment
UV_CACHE_DIR=../../../cache/uv UV_PYTHON_DOWNLOADS=never uv sync --frozen --no-build --python python3.14
cd ..

# 3. Node: the lockfile has no dependencies, so npm ci only checks it
node --version            # v24.18.0
npm_config_cache=../../cache/npm npm ci --prefix environment --ignore-scripts --no-audit --no-fund

# 4. Rust toolchain in the shared cache (does not touch ~/.rustup)
RUSTUP_HOME=../../cache/rustup CARGO_HOME=../../cache/cargo-home \
  rustup toolchain install 1.97.1 --profile minimal --target wasm32-wasip1 --no-self-update

# 5. Whamm at the artifact pin, with the recorded lockfiles
git clone https://github.com/ejrgilbert/whamm private/src-clone/whamm
git -C private/src-clone/whamm checkout f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b
sh environment/build_whamm.sh private/src-clone/whamm \
  environment/whamm-f7ffe1b10f68.Cargo.lock environment/whamm_core-f7ffe1b10f68.Cargo.lock

# 6. Artifact inputs (monitor scripts, 29 binaries, libraries, released CSVs)
sh environment/fetch_artifact.sh private/src-clone/artifact

# 7. Instrument the development slice (100 modules into private/out/whamm/)
python3 scripts/instrument.py results/preflight/instrument-dev.json
```

Step 7 and every later step write new files only; each script stops if its output already exists.

The Whamm commit used has no license file (Apache-2.0 was added to the repository later), so its clone, its binary and every module it emits stay under `private/`.

## Isolation

- Every timing and correctness run is started under `sandbox-exec -p '(version 1)(allow default)(deny network*)'` with an environment of only `PATH=/usr/bin:/bin`, `HOME=/var/empty`, `LANG=C` and `PYTHONDONTWRITEBYTECODE=1`, so no credentials are visible and network access is refused (`scripts/dev_run.py`). Runs made before 21:20 on 30 Nov 2026 used `HOME=private/scratch/home` instead.
- Guests run under WASI preview 1 with no preopened directories; they can write only to the stdout and stderr the timer hands them.
- Install hooks: `uv sync --no-build` accepts wheels only; `npm` runs with `--ignore-scripts` and installs nothing. The Rust build runs the build scripts of Whamm's crates.io dependencies, which is how any Cargo build works; Whamm's own `build.rs` was read before building.

## Checks

```sh
../../cache/wasmtime-v51.0.0-aarch64-macos/wasmtime --version   # wasmtime 51.0.0 (32656dc48 2026-11-20)
environment/.venv/bin/python -c "import importlib.metadata as m; print(m.version('wasmtime'))"   # 51.0.0
private/src-clone/whamm/target/release/whamm --version           # whamm 0.1.0
```

## Another machine

The sealed `inputs.lock.json` pins two Homebrew binaries by absolute path and sha256, and the sealed `scripts/protocol_common.py` starts Node by that path:

| Binary | Path | sha256 |
|---|---|---|
| Node 24.18.0 (V8 13.6.233.17) | `/opt/homebrew/Cellar/node@24/24.18.0/bin/node` | `72c18e2eeda260f67a5b2b66e96fa9b5ad82864676ebb54925695d87120cae3f` |
| Python 3.14.6, the interpreter behind `environment/.venv` | `/opt/homebrew/Cellar/python@3.14/3.14.6/Frameworks/Python.framework/Versions/3.14/bin/python3.14` | `4f00ea2ad53d62437a6a3946b73c73614a97e8accdc5b96dc095ea1a0d9c6a56` |

`scripts/eval_run.py`, and `scripts/instrument.py` and `scripts/minprobe.py batch` for the evaluation cohort, refuse to start when either file is missing or has another sha256. The tests, `prt check-seal`, `scripts/eval_analyze.py` and the validators do not need these binaries (the V8 memory test is skipped without the pinned Node).

To repeat the runs on another machine:

1. Use the same binaries. That needs an Apple-silicon Mac with Homebrew under `/opt/homebrew`, `node@24` 24.18.0 and `python@3.14` 3.14.6, where both binaries hash to the values above (`shasum -a 256 <path>`). Homebrew builds bottles per macOS release, so the same version number can still give another hash. When both match, the sealed commands in PROTOCOL.md run unchanged.
2. Otherwise, write a dated `AMENDMENT-<n>.md` before running. It records the new paths, versions (`node --version` gives v24.18.0, `node -p process.versions.v8` gives 13.6.233.17-node.50, Python 3.14.6, wasmtime 51.0.0) and sha256, and it adds copies of the runner, its constants and the lock under new file names, a seal under a new file name (`prt seal` never replaces `results/freeze.json`) and new run directories. Timings from other hardware are a new measurement: label them exploratory and do not hold them to the rerun tolerances in PROTOCOL.md, which assume this laptop.

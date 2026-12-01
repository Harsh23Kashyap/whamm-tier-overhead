#!/bin/sh
# Usage: sh environment/build_whamm.sh <whamm-checkout> [<Cargo.lock>] [<whamm_core Cargo.lock>]
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
CACHE=$(cd "$HERE/../../../cache" && pwd)
WHAMM=$1
TOOLCHAIN=1.97.1-aarch64-apple-darwin
PIN=f7ffe1b10f68f00a5ecf5e8453bdcd53db395b4b

export RUSTUP_HOME="$CACHE/rustup"
export CARGO_HOME="$CACHE/cargo-home"
export RUSTUP_TOOLCHAIN=1.97.1
# The cargo that build.rs spawns for whamm_core must be the pinned one, not a rustup proxy
# obeying whamm_core's nightly rust-toolchain.toml.
export PATH="$RUSTUP_HOME/toolchains/$TOOLCHAIN/bin:$PATH"
# build.rs reads whamm_core/target/... by relative path, so CARGO_TARGET_DIR must stay unset.
unset CARGO_TARGET_DIR RUSTFLAGS

head=$(git -C "$WHAMM" rev-parse HEAD)
if [ "$head" != "$PIN" ]; then
  echo "whamm checkout is at $head, expected $PIN" >&2
  exit 2
fi

LOCKED=""
if [ "$#" -ge 2 ]; then
  cp "$2" "$WHAMM/Cargo.lock"
  LOCKED="--locked"
fi
if [ "$#" -ge 3 ]; then
  cp "$3" "$WHAMM/whamm_core/Cargo.lock"
fi

rustc --version
cargo --version
cd "$WHAMM"
cargo build --release $LOCKED
ls -l target/release/whamm

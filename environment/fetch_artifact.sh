#!/bin/sh
# Usage: sh environment/fetch_artifact.sh <target-dir> (the patterns skip the V8, Pin and Wizard binaries)
set -eu
TARGET=$1
PIN=e393f5eb6d8292f9291b650c6c8094c987f09eda
git clone --filter=blob:none --no-checkout https://github.com/ejrgilbert/oopsla2025-whamm-artifact.git "$TARGET"
git -C "$TARGET" sparse-checkout set --no-cone \
  /README.md /LICENSE /run.sh /entrypoint.sh /.gitmodules /.gitignore /docker/ /src/ \
  /resources/monitors/whamm/ /resources/monitors/wasabi/ /resources/monitors/wizeng-native/ \
  /resources/suites/polybench/ /resources/suites/startup/ \
  /resources/orig-results/polybench-opts.csv /resources/orig-results/polybench-fmks.csv
git -C "$TARGET" checkout "$PIN"
git -C "$TARGET" rev-parse HEAD

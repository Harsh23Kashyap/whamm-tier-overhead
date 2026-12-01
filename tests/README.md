# Tests

Unit tests for the sealed scripts, on synthetic data only. The modules in `fixtures/` were written here by hand in the WebAssembly text format; none of them comes from Whamm.

- `test_minprobe.py`: the footnote-9 rewrite (`scripts/minprobe.py`) on the fixtures, the byte-identical round trip, and the memory tools (`scripts/wt_memory.py`, `scripts/v8_memory.mjs`) showing that the control leaves every memory identical and that the dense layout keeps the counts.
- `test_eval_run.py`: the cohort rule, cell order, seal and input checks, and the runner's refusals (no seal, existing run directory, run directory outside the package, changed input, module not matching its build log).
- `test_eval_analyze.py`: t quantiles against tables, the sign test, Holm, the seeded bootstrap, the cell-choice rule, the labels on synthetic runs with known K, the discordant-pair floor, and the correctness summary with a planted probe-memory difference.

Run from the package folder:

```
environment/.venv/bin/python -m unittest discover -s tests
```

With the system Python instead of the venv, the tests that need the wasmtime package are skipped. The pinned wasm-tools and Node binaries are needed for the rewrite and V8 tests; those are skipped when the binaries are missing.

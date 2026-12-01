# validate

These scripts check the stage 9 extension run and its clean rerun. Neither imports anything from `scripts/`, and both use only the Python standard library.

- `validate_extension.py` recomputes the sealed results from the raw outputs (cell files, progress logs, receipts, build logs, report captures and memory dumps) and compares them with `results/extension/correct.json` and `results/extension/analysis.json`. Its bootstrap uses its own seeds, and each interval must lie within 0.03 of the producer's bounds in log terms. Test decisions must agree, unless the producer's p-value lies within 3 standard errors of the validator's 400,000-resample value. It also plants 15 corruptions in memory, on top of the real files, and must reject each one. It writes `results/extension-validation.json`.
- `compare_rerun.py` compares a clean rerun with the first outputs under the rerun tolerances in PROTOCOL.md. It writes `results/rerun.json` and copies the rerun's summary files into `results/rerun-1/`.

Run from the package folder:

```
python3 validate/validate_extension.py
python3 validate/validate_extension.py --root private/rerun-1/projects/wasm-monitor-overhead-across-compiler-tiers --out ../../rerun-validation.json --no-corruption
python3 validate/compare_rerun.py
```

The validator's `--out` path is relative to `--root`. Each script refuses to overwrite its output. The raw inputs under `private/` (modules, report captures, memory dumps) must be present. They stay private because the Whamm commit used has no license.

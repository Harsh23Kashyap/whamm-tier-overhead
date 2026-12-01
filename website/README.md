# website

This folder holds the study's site: the finding, a replay inspector of the saved timings, the paper and what was reproduced, the extension, the clean rerun, methods and limits, and the evidence behind every sentence. It is a static site built with Vite and TypeScript, with no framework and no backend. The browser only draws the saved data; it runs nothing else.

## Build, check and preview

From this folder, with Node 24 and Python 3:

```
npm ci
npm run build      # build/project_data.py writes public/data.json, then tsc and vite build write dist/
npm run check      # build/check_projection.py, then the planted-corruption tests of both checkers
npm run preview    # serves dist/ on 127.0.0.1
```

`dist/` holds `index.html`, `404.html`, `data.json` and the hashed assets. Asset paths are relative. `SITE_BASE` sets the path the host serves the site under (for example `SITE_BASE=/study/ npm run build`); without it the build works under any path. Both pages carry `noindex`.

## Where the numbers come from

- `build/project_data.py` refuses to run unless `results/extension-validation.json` passed and every file it validated is unchanged, and unless the clean-rerun record and its kept outputs match the hashes recorded for them. It computes each program's values with the sealed analysis code, read only, and stops if any of them differs from `results/extension/analysis.json`.
- `build/check_projection.py` imports nothing from `scripts/`. It recomputes every run choice, median, uninstrumented time, relative overhead, k, noise envelope, movement, exclusion and minimal-probe ratio from the raw cells in `results/extension/eval-time-1/cells/` and compares them with `dist/data.json` and with the sealed analysis. It also checks the claims against `claims.json`, every number in the built pages and in the TypeScript string literals against the claims' display values and `claims-allow.txt`, and that the two claims marked `methods_and_limits_only` (C7 and C25, which compare the result with the paper) appear only under Methods and limits.
- Sentences that carry a result are the claim texts from `claims.json`, shown verbatim with their evidence label. Saved measurements in the inspector are marked `data-evidence` in the markup.

`tools/test_check_projection.py` plants ten corruptions in copies of `dist/` (a changed run, a changed k, a flipped movement, an edited claim, a shown value missing from its claim, a stale hash, an unbacked number in the page, a methods-only claim moved to the first screen and others) and passes only if the check rejects each one.

## The case record and its checker

The inspector's Download case record button saves one program's record: the saved runs of every cell it uses, the values derived from them, the cell's labels in both runs, the package version, the data file's sha256 and the claim ids. Check it from the package folder:

```
python3 website/tools/check_case_record.py case-v8-hotness-durbin.json --data website/dist/data.json --package .
```

It recomputes every derived value from the runs in the record, then compares the record with the data file and with the raw cells and the sealed analysis. `tools/test_check_case_record.py` accepts four real records (the default case, an excluded program, a cell whose rerun did not match and a cell that used its retry) and rejects eleven corrupted ones.

## Design and QA

- `UI-SPEC.md`: the design contract, written before the code. `palette.json`: every declared colour pair, light and dark. `design-entry.json`: the entry for the design registry.
- `UNSLOP_REVIEW.md`: the review of the QA screenshots against Unslop's signs of slop, with the fixes.
- `qa.config.json` drives the toolkit's QA runner; its reports, screenshots and history are in `../qa/`.
- Fonts, licences and provenance: `src/fonts/`. Icons and the Unslop credit: `../THIRD_PARTY_NOTICES.md`.

# Unslop review of the QA screenshots

Done on 1 Dec 2026 with Unslop by Damir Sokolovsky (github.com/heydamir/unslop, commit 620163e, CC-BY-4.0): its SKILL.md and `references/signs.md`, `tokens.md`, `visuals.md`, `effects.md` and `refs.md`. The screenshots were opened as images and read against every group in `signs.md`.

- Before: `qa/unslop/before/`, the 25 screenshots of the QA run generated at 02:10:31 UTC (report `qa/history/qa-report-2026-12-01T02-14-46-649Z.json`, 51 of 51 checks passed). It was the first run with every check passing.
- After: `qa/unslop/after/`, the same 25 names from the run generated at 02:30:43 UTC (`qa/qa-report.json`, 51 of 51 passed, Lighthouse localhost lab 100 for performance and accessibility on mobile and desktop).
- Two runs in between checked the fixes as they went in: 02:15:31 UTC (`qa/history/qa-report-2026-12-01T02-24-29-432Z.json`) and 02:25:17 UTC (`qa/history/qa-report-2026-12-01T02-29-59-008Z.json`), both 51 of 51.

## Direction the review held the screens to

From `UI-SPEC.md`:

- Product: a replay of saved timings from 24 PolyBench/C programs, each rewritten by Whamm and timed on the baseline and the optimizing compiler of wasmtime and V8.
- Character: exact, plain, mechanical.
- World: a compiler's two passes over one module, probe listings, a stopwatch's median, a log ruler around k = 1.
- Moments: the k lanes, and the two-tier bars of one case.
- Signature: the k = 1 spine with the tie band.

The audit found light slop: a designed screen with a handful of signs left, so the review ran in polish mode. It fixed only what the audit found and kept the palette, type, layout and visuals.

## Signs found and fixed

| Sign (signs.md group) | Where, before | Fix | Screenshot names, before and after |
|---|---|---|---|
| Every element highlighted, so nothing stands out (Surfaces and color) | The Moved column of the program table painted all 24 words ochre or blue, repeating what the lanes already show | Table words are secondary text. Colour stays on the ticks, the lane labels and the case's k figure | `desktop-home.png`, `step-sort-by-k.png` |
| Heavy active states; more than one accent block in the chrome (Components; tokens.md, Buttons and active state) | Three pressed segments (engine, monitor, run) were solid ink blocks, beside two ink primary buttons, all around the lanes | A pressed segment is the raised surface with a 2px ink edge. Solid ink is kept for the two primary actions, Inspect a program and Download case record | `desktop-home.png`, `desktop-dark.png`, `step-choose-wasmtime.png` |
| Arbitrary spacing values (Spacing) | Segment padding 6 and 14px, lane and table-cell padding 6px, disclosure summary 6px, header links 10px | Moved to the 4px scale: 8, 12 and 16px | `desktop-home.png`, `tablet-home.png` |
| Trailing period on a label (Copy) | The case status read "higher beyond run-to-run noise." while the same line in the saved case had no period | No period on the label line; the clean-rerun note became its own sentence | `desktop-home.png`, `step-switch-to-the-clean-rerun.png` |
| Things not lining up: identifiers broken inside a word (Spacing; Details) | At phone width the program table showed `covarian` / `ce`, `correlat` / `ion` and `jacobi-` / `1d`, because code text was allowed to break anywhere | Identifiers in tables stay whole; the tables scroll inside their named regions | `phone-home.png`, `phone-text-250.png` |
| One soft shadow on one card (Surfaces and color; tokens.md, Depth) | The saved-case card carried a grey shadow; the case sheet and program table did not | Shadow removed; every panel takes its depth from the surface step and a hairline | `desktop-home.png`, `desktop-light.png` |
| Chart detail lost on the active state (Components, charts) | In dark mode the tie band took the same fill as the selected lane's raised surface and disappeared from that lane | The selected lane draws the band in its own fill, light and dark | `desktop-dark.png`, `desktop-home.png` |
| Equal blocks in an uneven grid (Components; Layout) | The four probe listings wrapped three and one | Two pairs: Whamm's counter beside the minimal counter, Whamm's flag beside the minimal flag | `desktop-expanded.png`, `step-open-the-control-disclosure.png` |
| Table that hides its values (Components; Details, table states) | In the timed-runs table a long path column pushed the seven runs out of view | One path pattern in the caption; the columns are cell, attempt, median and the timed runs | `desktop-expanded.png`, `tablet-expanded.png` |
| Labels nobody explains (Template look) | Evidence labels such as "fresh reproduced" sat under every claim with no key | A glossary of the seven labels in the evidence section, and every label links to it | `desktop-expanded.png`, `phone-expanded.png` |
| Hyphenated prose at desktop width (Type) | Paragraphs broke words such as "en-gines" and "moni-tors" at full width | Automatic hyphenation only below 768px, where narrow columns need it | `desktop-expanded.png`, `tablet-text-200.png` |

## Fixed before the review screenshots were saved

The first QA run (02:02:36 UTC, 38 of 51 passed, report kept in `qa/history/`) also showed an empty band at the top right of the first screen: the title sat in a full-width row above the two columns (Layout: compose the first screen as a whole). The title moved into the left column beside the saved case, and the saved case gained the V8 hotness lane with durbin marked. V8 moved ahead of wasmtime in the controls and lanes to match the first screen, the lane heads were stacked and the lede stopped hyphenating. The QA runner overwrites its screenshots on each run, so no before image of that state exists.

## Checked and absent

No gradient on any surface, text or button; no glows, blobs, neon borders or glass. No emoji. No weights above 600, no tracked uppercase labels, no italic emphasis, no negative tracking on small text. No pills, PRO or New badges, sparklines or rainbow bars. One primary and one secondary action on the first screen, no badge above the headline, no trust claims. No looping or floating motion and no entrance motion; the only press feedback is a 0.98 scale; the step replay animates transform and opacity only. No exclamation mark in interface text (the paper's own title keeps its one). No hype words and no invented data: every value on the page comes from `data.json` or `claims.json`.

## Judged deliberate and kept

- Monospace for monitor and program names. These are identifiers from the artifact (Whamm's monitor scripts and the PolyBench/C program files), not data labels. Numbers use the text face with tabular figures.
- Two data hues in the lanes. Blue and ochre are the two directions of the decision rule, grey is within noise, and no third hue appears.
- The hatched monitor segment. It is one ink in a repeating pattern, the drafting convention for added material, not a gradient.
- The dashed border of a disabled button. It marks the state within the same ink family.

## Checklist after the fixes

The direction lines are written and followed. Spacing sits on the 4px scale. The neutral ramp has three text roles and no coloured chrome accent. There are no gradients, glows or emoji, one icon set at 18px with a 1.5 stroke, and weights of 400 and 600. Short labels end without periods, numbers share one format per kind with tabular figures, nested radii follow 8 and 12, and the table rows read apart (header, value, selected row and keyboard focus). The first screen has no dead band at the top, and nothing loops. Template check: with another study's name on it, the screen would no longer fit, because the lanes, the probe listings and the two-tier bars are drawn from this study's own data and rule.

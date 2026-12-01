# UI-SPEC: Whamm across compiler tiers

Written on 1 Dec 2026, before any site code. The site is a replay inspector for one sealed timing study, with the paper and the extension explained around it. It is built with Vite and TypeScript and has no framework.

## Audience and job

Readers: the Whamm paper's authors and other compiler and runtime researchers.

Job, in this order:

1. On the first screen, read the question, the measured V8 result with its denominator, the minimal-probe control's result and one saved case drawn to scale.
2. Pick any engine, monitor and program, and see the saved timings behind that program's k: the medians of the timed runs, the uninstrumented time on each tier, both relative overheads, k and its run-to-run noise envelope.
3. Compare decisions: the first run against the clean rerun, and Whamm's probe against the minimal probe.
4. Download a case record that a bundled checker recomputes and accepts.
5. Read what the paper did, what this study reproduced and how close it came, the extension's methods and limits, and the evidence behind every sentence.

## Direction

- Product: a replay of saved measurements from 24 PolyBench/C programs, each rewritten by Whamm and timed on the baseline and the optimizing compiler of wasmtime and of V8.
- Character: exact, plain, mechanical.
- World: a compiler making two passes over the same module, probe sites in an instruction listing, a stopwatch's median, and a log ruler on which 1 means the monitor kept the same share of run time on both tiers.
- Moments: the k lanes (below), and the two-tier bars of one case, where the program's own time is a solid bar and the monitor's added time is a hatched extension of it, drawn to one time scale for both tiers.
- Signature: the k = 1 spine with the tie band around it, which runs through every lane and every k figure on the page.

## Type pairing

- Atkinson Hyperlegible Next (Braille Institute, OFL-1.1) for text, headings and controls, at weights 400 and 600 only.
- Atkinson Hyperlegible Mono (same foundry and licence) for code, program names, engine flags, file paths and hashes.
- The page is dense with identifiers and numbers (`jacobi-1d`, `2mm`, `i32.const 1`, sha256 prefixes), and both faces draw 0 and O, 1, l and I so that they cannot be confused. The mono shares the text face's proportions, so an identifier inside a sentence does not jump in size.
- Figures use `font-variant-numeric: tabular-nums lining-nums`.
- Self-hosted woff2 files with the OFL text next to them, from the google/fonts repository. No font CDN at run time.

| Role | Size | Weight | Line height |
|---|---|---|---|
| Meta, captions, axis labels | 0.875rem | 400 | 1.45 |
| Body, controls | 1rem | 400 | 1.6 (prose), 1.4 (controls) |
| Lede, h3 | 1.125rem | 400, h3 600 | 1.5 |
| h2 | 1.5rem | 600 | 1.25 |
| Case figures | 1.75rem | 600 | 1.1 |
| h1 | clamp(1.75rem, 1.2rem + 1.6vw, 2.25rem) | 600 | 1.15 |

All sizes are in rem, so 200% and 250% text scale everything. No uppercase tracked labels, no italic for emphasis, no negative letter spacing below 2rem.

## Palette and contrast

The neutral ramp is a very slightly green-grey drafting paper, so that the only saturated colour on the page is the data's direction. The chrome has no coloured accent: primary buttons are ink on paper, and a pressed control is a raised surface with an ink edge. Blue and ochre appear only in the lanes and their labels, the case sheet's k figure and the result table, where blue means k below 1 and ochre means k above 1.

| Role | Light | Dark |
|---|---|---|
| Page | #f3f5f4 | #121614 |
| Surface (panels, table) | #fbfcfb | #181d1b |
| Raised (selected lane, inputs, hatch ground) | #e9edeb | #212825 |
| Text | #17201d | #e6ebe8 |
| Secondary text | #3e4a46 | #b4beba |
| Muted text | #5a6662 | #95a09b |
| Hairline (decorative dividers) | #d5dcd9 | #2e3633 |
| Control border | #7b8682 | #6b7672 |
| k below 1 (lower) | #285f8f | #86b6e3 |
| k above 1 (higher) | #9a5a12 | #e2a65c |
| Within noise tick | #6f7a76 | #8f9a95 |
| Tie band fill | #e2e7e4 | #232a27 |
| Tie band fill on the selected lane | #d9dfdc | #2d3632 |
| Button fill | #17201d with #ffffff text | #e6ebe8 with #121614 text |

Measured ratios (WCAG, `prt contrast`), light: text on page 15.21, secondary 8.44, muted 5.46 on page and 5.06 on raised, lower 6.54 and higher 5.31 on surface, the within-noise tick 4.32 on surface, the control border 3.44 on page and 3.19 on raised, white on the button 16.66. Dark: text 15.13, muted 6.32 on surface, lower 7.98, higher 8.00, tick 5.87, border 3.62. Every pair, 49 in all, is declared in `palette.json`; QA rechecks them.

Blue against ochre stays distinguishable under the common colour-vision deficiencies, and no meaning rests on colour alone: lower and higher ticks also sit on opposite sides of the spine, within-noise ticks are shorter, and every value is in the program table.

## Spacing and shape

- 4px grid: 4, 8, 12, 16, 24, 32, 48, 64. Inside a control 8 to 12, inside a group 8 to 16, between groups 24, between sections 48 to 64.
- Radius: controls 8, panels 12, nothing is a pill. Inner radius is the outer radius minus the padding.
- Depth comes from surface steps and hairlines only, with no shadows, glows or gradients between hues. The hatch is a repeating pattern in one ink.
- Content width up to 1320px with 32px page padding on desktop, 16px on phone. Prose blocks stop at 68ch.

## Layout archetype

A two-column first screen: the title, question and finding on the left, one saved case drawn to scale on the right. Below it the inspector: a control row, the eight k lanes at full width, then the case sheet beside the program table. Then labelled sections with disclosures: the paper and what was reproduced, the extension, validation and the clean rerun, methods and limits, evidence and sources.

```
+--------------------------------------------------------------+
| Whamm across compiler tiers            Inspector  Paper  ... |
| h1, byline, status            | Saved case: durbin, V8,      |
| question (C1)                 | hotness                      |
| V8 result (C3)                | Liftoff  [####|////////]     |
| control result (C8)           | TurboFan [##|////////]       |
| [Inspect a program]           | k, and durbin in its lane    |
+--------------------------------------------------------------+
| Engine [V8][wasmtime]  Monitor [icount][imix][hotness][ic]   |
| Run [first run][clean rerun]                                 |
| k lanes, all eight, full width                               |
|  V8 icount        |||:||           lower  K 0.30 (...)       |
|  ...                                                         |
| case sheet: bars, 5-step      | program table: filter, sort, |
| derivation, compare, runs,    | 24 rows                      |
| download                      |                              |
+--------------------------------------------------------------+
| The paper | Extension | Rerun | Methods and limits | Evidence |
```

Alignment: everything left aligned; numbers right aligned in tables. On tablet and phone the columns stack in reading order: finding, saved case, controls, lanes, case sheet, table.

## Signature visualisation

The k lanes, drawn from the study's own decision rule. One lane per engine and monitor (8 lanes). Each of the 24 programs is a short vertical tick placed at its k on a log axis. A tick is solid blue when the program's k stayed below 1 for every choice of each cell's value within its timed runs, solid ochre when it stayed above 1, and short grey when the noise envelope crosses 1. The cell's K is a tall ink bar with its 95% interval as a bracket, the tie margin 0.80 to 1.25 is a band behind the spine at k = 1, and the lane's label (lower, higher, inconclusive) is written beside it. The selected program is marked in all eight lanes at once, so one program can be followed across engines and monitors. Clicking anywhere in a lane selects the program nearest to that point; the program table is the keyboard path to the same selection.

In clean-rerun mode the lanes show the rerun's k values in ink with no noise class, because the rerun's raw timing cells stay with the private rerun copy and only its per-program k values and cell counts are public (`results/rerun-1/analysis.json`, `results/rerun.json`).

Supporting figures: the two-tier bars of the case sheet, and a two-column listing of Whamm's counter and flag probes against the minimal probe in the control section.

## Number rule

1. Every number in a sentence comes from a claim. Prose that carries a result is the claim's text from `claims.json`, shown verbatim with its evidence label and id. Short figures (a K in the result table, an interval bound) are stored as a pair of claim id and display value, and `build/check_projection.py` checks that the value is in that claim's `display_values` and equals the sealed value at that rounding.
2. Template text (headings, labels, help) holds no number except structural ones listed in `claims-allow.txt` (step numbers, axis ticks, citation parts). The prt claims scan checks the built HTML; `check_projection.py` also scans the TypeScript string literals.
3. Saved measurements in the inspector (run times, medians, uninstrumented times, relative overheads, per-program k, and the clean rerun's cell summaries) are evidence values, not claims. They come from `data.json`, which `build/project_data.py` writes from the validated results, and `check_projection.py` recomputes each of them from the raw cell files without importing producer code. Each is shown next to its source file.

## Control states

| Control | States |
|---|---|
| Engine, monitor, run (toggle buttons in labelled groups, `aria-pressed`) | idle, hover (surface step), pressed (raised surface with a 2px ink edge), focus (3px ink outline, 2px offset), disabled not used |
| Playback (Play or Resume, Pause, Reset, Previous step, Next step) | idle, playing, paused, done; Play hidden under reduced motion; step buttons disabled at the ends; whole stepper disabled with a reason for an excluded case |
| Program table (filter input, sort buttons with `aria-sort`, a select button per row) | idle, selected row (raised surface, "selected" text), empty filter result with a Clear filter button, one result, all 24 |
| Download case record | idle, focus; the record for an excluded case says so and still checks |
| Data load | loading (`aria-busy`, text), error with the HTTP status or parse reason and a Retry button, ready |
| Preferences (last engine, monitor, run and program) | read and written in try and catch; denied or corrupt storage falls back to the default case |

## Motion

- No entrance motion and no loops.
- One user-started, finite replay: the five steps of how the selected case's k is computed (baseline program alone, baseline with the monitor, optimizing program alone, optimizing with the monitor, k). Each step animates one bar segment with `transform: scaleX` and fades in its row, 600 ms with `cubic-bezier(0.22, 1, 0.36, 1)`, then holds for 900 ms. Pause, Resume, Reset and direct stepping in both directions.
- The replay pauses when the tab is hidden and does not resume by itself.
- Reduced motion: Play is hidden, the finished derivation is shown, and the step buttons change the state instantly.
- Hover and press feedback: colour and surface changes in 120 ms. Nothing scales on hover.
- Print shows the finished derivation and hides the controls.

## Copy tone

Plain and technical, sentence case, active voice. Numbers carry denominators ("23 of 24 programs"). Controls say what they do ("Download case record"). Errors say what failed and offer Retry. Result sentences are the claims, unchanged. The comparison with the paper's expectation (claims C7 and C25) appears only under Methods and limits, as a difference in setup, never as a heading or on the first screen. The site never says the paper is wrong, never calls Whamm's code slow on an optimizing tier, and never uses the wasmtime instr-coverage label as a conclusion.

## References used

| Reference | Decision it informed | How it was checked |
|---|---|---|
| Unslop, Damir Sokolovsky, CC-BY-4.0, commit 620163e (SKILL.md and references/signs.md, tokens.md, visuals.md, effects.md, refs.md) | The direction lines above; quiet ink chrome with colour only in the data; one moment per screen; the 4px scale, two weights and no tracked uppercase; the screenshot review in UNSLOP_REVIEW.md | Review of the QA screenshots against signs.md, recorded in UNSLOP_REVIEW.md |
| Atkinson Hyperlegible Next and Mono, Braille Institute, OFL-1.1, from github.com/google/fonts | The type pairing, for unambiguous digits and identifiers | Rendered at 100%, 200% and 250% text in the QA screenshots |
| W3C ARIA Authoring Practices: button (toggle), disclosure, sortable table | Toggle buttons with `aria-pressed` in groups with an accessible name; `details` disclosures; sort buttons inside the column headers with `aria-sort` | QA keyboard pass and axe on the default and expanded states |
| web.dev, "prefers-reduced-motion", and MDN, Web Animations API | The replay animates only transform and opacity, the reduced path shows the finished state, and no data or control waits for an animation to end | QA reduced-motion and hidden-tab checks |
| A two-pass design method from Anthropic's published frontend-design guidance | Token plan first, then a critique against five common default looks: no cream with terracotta, no near-black with one acid accent, no broadsheet hairline columns, no identical card grid, no tracked eyebrows or arrow glyphs on links | The Unslop review |

Icons: six Lucide icons (play, pause, rotate-ccw, chevron-left, chevron-right, download), ISC licence (three derive from Feather, MIT), inlined as SVG at 18px with a 1.5 stroke, in the text colour.

## UI states to cover

Loading, error with Retry, corrupt data, ready. Excluded case (jacobi-1d in the first run). A cell where the rerun did not match (wasmtime instr-coverage). A program missing from one run. Filter with no match, one match and all 24. Long names (`floyd-warshall`, `instr-coverage`). 200% and 250% text. Light and dark. Reduced motion. Print.

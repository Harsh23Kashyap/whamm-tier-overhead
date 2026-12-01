# Third-party notices

This package's own code and text are by Harsh Kashyap, written., and are under the MIT License in `LICENSE`. The works below are used under their own licences. The research inputs are listed with hashes in `SOURCES.md`, and `DATA_AND_LICENSES.md` says which of them this repository leaves out.

## Shipped in the website build

### Atkinson Hyperlegible Next and Atkinson Hyperlegible Mono

Fonts by the Braille Institute, Applied Design Works, Elliott Scott, Megan Eiswerth and Letters From Sweden. Copyright 2020-2024 The Atkinson Hyperlegible Next Project Authors and The Atkinson Hyperlegible Mono Project Authors. Licensed under the SIL Open Font License, Version 1.1. The licence text (`LICENSE`, unchanged from the upstream `OFL.txt`) and the provenance note (`SOURCE.txt`) sit next to each font file in `website/src/fonts/`. The files are the Latin subsets served by Google Fonts from github.com/google/fonts (`ofl/atkinsonhyperlegiblenext`, `ofl/atkinsonhyperlegiblemono`), retrieved on 1 Dec 2026 and not modified.

### Lucide icons

Six icons (play, pause, rotate-ccw, chevron-left, chevron-right and download), from lucide-static 1.68.0, inlined in `website/src/icons.ts` at a different size and stroke width.

ISC License. Copyright (c) 2026 Lucide Icons and Contributors. Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies. THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

The chevron-left, chevron-right and download icons are derived from the Feather project. The MIT License (MIT). Copyright (c) 2013-present Cole Bemis. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Used as guidance, not shipped

### Unslop

unslop was created by Damir Sokolovsky (@heydamir, https://x.com/heydamir), https://github.com/heydamir/unslop, commit 620163e. Licensed under Creative Commons Attribution 4.0 International (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). Its skill and its references (`signs.md`, `tokens.md`, `visuals.md`, `effects.md`, `refs.md`) were read and applied as design guidance: the direction lines and spacing, type and colour rules in `website/UI-SPEC.md`, and the review of the QA screenshots against its signs of slop in `website/UNSLOP_REVIEW.md`. Changes: the guidance was paraphrased, applied to this study's own design and condensed. No Unslop text, code or image is included in the site.

## Build tools, not shipped

Vite 7.3.8 (MIT) and TypeScript 5.9.3 (Apache-2.0) build the site; their exact versions and those of their dependencies are pinned in `website/package-lock.json`. The build output contains only this package's code, the fonts and the icons above.

## Research inputs, not redistributed

- The paper: E. Gilbert, M. Schneider, Z. An, S. Thalanki, W. Bowman, A. Y. Bai, B. L. Titzer and H. Miller, "Debugging WebAssembly? Put Some Whamm on It!", PACMPL 9 (OOPSLA2), Article 346, 2025, https://doi.org/10.1145/3763124. Licensed under CC BY 4.0. `FINDINGS.md` quotes two sentences of its Section 5.2.4 with this attribution, unchanged. No figure is copied or redrawn.
- The paper's artifact, https://github.com/ejrgilbert/oopsla2025-whamm-artifact, commit `e393f5eb6d82`, under the Apache License 2.0. Its PolyBench/C programs, monitor scripts, runtime libraries and released CSVs are named and hashed here, not copied.
- PolyBench/C, under the Ohio State University distribution terms recorded in `SELECTION.md`: redistribution keeps the notice, no endorsement is implied, and the user carries an indemnity clause. No PolyBench/C file is redistributed here.
- Whamm, https://github.com/ejrgilbert/whamm, commit `f7ffe1b10f68`. That commit has no licence file. It was built and run as a tool on the study's laptop, and none of its code, binaries or outputs is redistributed.

## Tools that produced the results, not redistributed

- wasmtime 51.0.0 (command-line tool and Python package) and wasm-tools 1.263.0, by the Bytecode Alliance: Apache-2.0 WITH LLVM-exception. Release files are pinned by sha256 in `environment/tools.lock.json` and `environment/uv.lock`.
- Node.js 24.18.0 (MIT) with V8 13.6.233.17 (BSD-3-Clause).
- Python 3.14.6 (PSF License Version 2) and uv 0.11.31 (MIT or Apache-2.0).
- Rust 1.97.1 (MIT or Apache-2.0) built Whamm. Whamm's Rust dependencies are pinned in `environment/whamm-f7ffe1b10f68.Cargo.lock` and `environment/whamm_core-f7ffe1b10f68.Cargo.lock`, each under its own licence, and were used only for that build.
- Playwright 1.65.1 (Apache-2.0), axe-core 4.14.1 through @axe-core/playwright (MPL-2.0) and Lighthouse 13.6.0 (Apache-2.0) ran the site checks whose reports are in `qa/`. None of them is part of this repository.

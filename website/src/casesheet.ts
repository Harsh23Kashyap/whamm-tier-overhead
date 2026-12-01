import type { Engine, RunEntry, StudyData } from "./data";
import { el, kOf, ms, moveText, ratio } from "./format";
import { icon } from "./icons";
import { Playback, reducedMotion, type PlayState } from "./playback";
import type { Selection } from "./state";

const STEPS = 5;
const EASE = "cubic-bezier(0.22, 1, 0.36, 1)";
const BASES = ["base", "base-mid", "base-post"];
const BASE_NAMES: Record<string, string> = { base: "first base cell", "base-mid": "middle base cell", "base-post": "last base cell" };
const ATTEMPT: Record<string, string> = { ok: "first", retry: "retry", noisy: "noisy, not used", failed: "failed", missing: "missing" };
// The sealed analysis names exclusions tersely; these are the same reasons in a sentence.
const EXCLUDED: Record<string, string> = {
  "uninstrumented cells": "too few of its uninstrumented cells met the spread limit on one tier",
  noisy: "its monitor cell stayed above the spread limit after the retry",
  correctness: "a correctness check failed",
};

export interface TierView {
  tier: string;
  name: string;
  role: string;
  tu: number | null;
  t: number | null;
  tMin: number | null;
  ro: number | null;
  usableBases: number;
  cells: { variant: string; label: string; entry: RunEntry }[];
}

export function engineOf(data: StudyData, id: string): Engine {
  return data.engines.find((e) => e.id === id)!;
}

export function tierView(data: StudyData, tier: string, role: string, program: string, monitor: string): TierView {
  const row = data.runs[tier][program];
  const at = (variant: string) => row[data.variants.indexOf(variant)];
  const perSite = data.variants.includes(`${monitor}-min-noreport`);
  const cells = BASES.map((v) => ({ variant: v, label: `program alone, ${BASE_NAMES[v]}`, entry: at(v) }));
  cells.push({ variant: `${monitor}-noreport`, label: `with ${monitor}`, entry: at(`${monitor}-noreport`) });
  if (perSite) cells.push({ variant: `${monitor}-min-noreport`, label: `minimal probe for ${monitor}`, entry: at(`${monitor}-min-noreport`) });
  const tu = data.tu[tier][program];
  const t = at(`${monitor}-noreport`)[1];
  return {
    tier, role, name: data.tier_names[tier], tu, t,
    tMin: perSite ? at(`${monitor}-min-noreport`)[1] : null,
    ro: tu && t ? t / tu : null,
    usableBases: BASES.filter((v) => at(v)[0] === "ok" || at(v)[0] === "retry").length,
    cells,
  };
}

export function tierViews(data: StudyData, sel: { engine: string; monitor: string; program: string }): [TierView, TierView] {
  const eng = engineOf(data, sel.engine);
  return [tierView(data, eng.base, "baseline compiler", sel.program, sel.monitor), tierView(data, eng.opt, "optimizing compiler", sel.program, sel.monitor)];
}

// Both tiers share one time scale, so the optimizing tier's shorter program bar shows its speedup directly.
export function bars(data: StudyData, sel: { engine: string; monitor: string; program: string }): HTMLElement {
  const views = tierViews(data, sel);
  const scale = Math.max(...views.flatMap((v) => [v.tu ?? 0, v.t ?? 0]));
  const wrap = el("div", { class: "tier-rows" });
  views.forEach((v, i) => {
    const track = el("div", { class: "track" });
    const values = el("p", { class: "tier-values" });
    if (v.tu && v.t && scale > 0) {
      track.append(
        el("span", { class: "seg seg-prog", "data-step": String(2 * i + 1), style: `width: ${(v.tu / scale) * 100}%` }),
        el("span", { class: "seg seg-mon", "data-step": String(2 * i + 2), style: `width: ${(Math.max(0, v.t - v.tu) / scale) * 100}%` }));
      values.append(
        el("span", { "data-evidence": "measurement" }, `program alone ${ms(v.tu)}`),
        el("span", { "data-evidence": "measurement" }, `with ${sel.monitor} ${ms(v.t)}`),
        el("span", { "data-evidence": "measurement" }, `RO ${ratio(v.ro)}`));
    } else {
      values.append(el("span", { "data-evidence": "measurement" }, `no usable uninstrumented time: ${v.usableBases} of ${BASES.length} base cells met the spread limit`));
    }
    wrap.append(el("div", { class: "tier-row" },
      el("p", { class: "tier-head" }, el("span", { class: "tier-name" }, v.name), " ", el("span", { class: "tier-role" }, v.role)),
      track, values));
  });
  wrap.append(el("p", { class: "fine" }, "Solid: the program alone. Hatched: the time the monitor adds. Both tiers are drawn to one time scale."));
  return wrap;
}

export class CaseSheet {
  private playback: Playback;
  private sel!: Selection;

  constructor(private data: StudyData, private els: { title: HTMLElement; status: HTMLElement; bars: HTMLElement; derivation: HTMLOListElement; play: HTMLButtonElement; reset: HTMLButtonElement; prev: HTMLButtonElement; next: HTMLButtonElement; playstate: HTMLElement; compare: HTMLElement; runs: HTMLElement; exportBtn: HTMLButtonElement }) {
    this.playback = new Playback(STEPS, 1500, (step, animate) => this.showStep(step, animate), (state, step) => this.showState(state, step));
    els.play.addEventListener("click", () => this.playback.toggle());
    els.reset.addEventListener("click", () => this.playback.reset());
    els.prev.addEventListener("click", () => this.playback.stepBy(-1));
    els.next.addEventListener("click", () => this.playback.stepBy(1));
    els.reset.innerHTML = `${icon("reset")}<span>Reset</span>`;
    els.prev.innerHTML = icon("prev");
    els.next.innerHTML = icon("next");
    els.exportBtn.innerHTML = `${icon("download")}<span>Download case record</span>`;
    const syncMotion = () => { els.play.hidden = reducedMotion.matches; this.showState(this.playback.state, this.playback.step); };
    reducedMotion.addEventListener("change", syncMotion);
    syncMotion();
  }

  render(sel: Selection): void {
    this.sel = sel;
    const { data, els } = this;
    const eng = engineOf(data, sel.engine);
    const row = data.cases[`${sel.engine}/${sel.monitor}`][sel.program];
    els.title.replaceChildren(el("code", { id: "case-program" }, sel.program), el("span", { class: "case-sub" }, `${eng.name}, ${sel.monitor}, first-run timings`));
    const k = kOf(row.log_k);
    const status: (Node | string)[] = [];
    if (k !== null) status.push(el("span", { class: `case-k move-${row.move}`, "data-evidence": "measurement" }, `k ${ratio(k)}`), ` ${moveText(row.move)}`);
    else status.push(el("strong", {}, "Excluded from this cell in the first run: "), EXCLUDED[row.excluded ?? ""] ?? row.excluded ?? "");
    if (sel.run === "rerun") {
      const rk = kOf(row.rerun_log_k);
      status.push(el("span", { class: "case-note", "data-evidence": "measurement" }, rk !== null ? `Clean rerun: k ${ratio(rk)}. ` : `Clean rerun: not in the cell (${EXCLUDED[row.rerun_excluded ?? ""] ?? row.rerun_excluded}). `,
        "The rerun's raw timings stay with the private rerun copy, so the steps below are the first run's."));
    }
    els.status.replaceChildren(...status);
    els.bars.replaceChildren(bars(data, sel));
    els.derivation.replaceChildren(...this.steps(sel));
    els.compare.replaceChildren(...this.compare(sel));
    els.runs.replaceChildren(this.runsTable(sel));
    const usable = k !== null;
    for (const b of [els.play, els.reset, els.prev, els.next]) b.disabled = !usable;
    this.playback.showAll();
  }

  private steps(sel: Selection): HTMLLIElement[] {
    const [b, o] = tierViews(this.data, sel);
    const row = this.data.cases[`${sel.engine}/${sel.monitor}`][sel.program];
    const tierLines = (v: TierView, first: number): HTMLLIElement[] => [
      el("li", { "data-step": String(first) }, el("span", { class: "step-tier" }, `${v.name}, program alone. `),
        v.tu ? el("span", { "data-evidence": "measurement" }, `Tu = ${ms(v.tu)}, the geometric mean of the medians of its ${v.usableBases} usable base cells.`)
          : el("span", { "data-evidence": "measurement" }, `No usable uninstrumented time: ${v.usableBases} of ${BASES.length} base cells met the spread limit.`)),
      el("li", { "data-step": String(first + 1) }, el("span", { class: "step-tier" }, `${v.name}, with ${sel.monitor}. `),
        el("span", { "data-evidence": "measurement" }, v.ro ? `T = ${ms(v.t)}, so RO = T / Tu = ${ratio(v.ro)}.` : `T = ${ms(v.t)}; RO cannot be formed without Tu.`)),
    ];
    const last = el("li", { "data-step": String(STEPS) }, el("span", { class: "step-tier" }, "Both tiers. "));
    if (row.log_k !== null && row.envelope && b.ro && o.ro) {
      last.append(el("span", { "data-evidence": "measurement" },
        `k = (RO_opt - 1) / (RO_base - 1) = (${ratio(o.ro)} - 1) / (${ratio(b.ro)} - 1) = ${ratio(Math.exp(row.log_k))}. Over every choice of each cell's value within its timed runs, k stays between ${ratio(row.envelope[0])} and ${ratio(row.envelope[1])}, so this program moved ${moveText(row.move)}.`));
    } else {
      last.append(`This program is not in the cell: ${EXCLUDED[row.excluded ?? ""] ?? row.excluded}.`);
    }
    return [...tierLines(b, 1), ...tierLines(o, 3), last];
  }

  private compare(sel: Selection): Node[] {
    const cell = `${sel.engine}/${sel.monitor}`;
    const info = this.data.cells[cell];
    const row = this.data.cases[cell][sel.program];
    const p = (x: number) => (x < 0.001 ? "below 0.001" : ratio(x));
    const summary = (run: typeof info.first) => `${run.label}, with ${run.discordant[0]} programs lower and ${run.discordant[1]} higher beyond noise out of ${run.n} usable (sign test p ${p(run.sign_test_p)})`;
    const first = kOf(row.log_k);
    const rerun = kOf(row.rerun_log_k);
    const out: Node[] = [
      el("h4", {}, "First run and clean rerun"),
      el("dl", { class: "pair-list" },
        el("dt", {}, "First run"),
        el("dd", { "data-evidence": "measurement" }, first !== null ? `k ${ratio(first)}, ${moveText(row.move)}. ` : `not in the cell (${row.excluded}). `, `Cell: ${summary(info.first)}.`),
        el("dt", {}, "Clean rerun"),
        el("dd", { "data-evidence": "measurement" }, rerun !== null ? `k ${ratio(rerun)}. ` : `not in the cell (${row.rerun_excluded}). `, `Cell: ${summary(info.rerun)}.`)),
    ];
    if (!info.label_matched) out.push(el("p", { class: "nonmatch-note" }, "The clean rerun did not match: the cell's label changed between the two runs, so no conclusion rests on it."));
    const control = this.data.control[cell];
    out.push(el("h4", {}, "Whamm's probe and the minimal probe"));
    if (!control) {
      out.push(el("p", {}, `Whamm already emits the minimal update for the global counters, so ${sel.monitor} has no separate control.`));
      return out;
    }
    const c = control[sel.program];
    const tbody = el("tbody");
    for (const v of tierViews(this.data, sel)) {
      const g = c.log_g[v.tier];
      tbody.append(el("tr", {},
        el("th", { scope: "row" }, v.name),
        el("td", { class: "num", "data-evidence": "measurement" }, v.tu && v.t ? ms(v.t - v.tu) : "none"),
        el("td", { class: "num", "data-evidence": "measurement" }, v.tu && v.tMin ? ms(v.tMin - v.tu) : "none"),
        el("td", { class: "num", "data-evidence": "measurement" }, g === null ? "not formed" : ratio(Math.exp(g)))));
    }
    out.push(
      el("div", { class: "scroll-region", role: "region", "aria-label": "Whamm's probe and the minimal probe", tabindex: "0" },
        el("table", { class: "mini" },
          el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Tier"), el("th", { scope: "col", class: "num" }, "Added time, Whamm"), el("th", { scope: "col", class: "num" }, "Added time, minimal probe"), el("th", { scope: "col", class: "num" }, "Ratio"))),
          tbody)),
      el("p", { class: "fine", "data-evidence": "measurement" }, c.log_k_min !== null ? `With the minimal probe this program's k is ${ratio(Math.exp(c.log_k_min))}. A ratio is left out when either probe's relative overhead is below the protocol's floor.` : `With the minimal probe this program is not in the cell: ${c.excluded_min}.`));
    return out;
  }

  private runsTable(sel: Selection): HTMLTableElement {
    const tbody = el("tbody");
    for (const v of tierViews(this.data, sel)) {
      tbody.append(el("tr", { class: "group-row" }, el("th", { scope: "colgroup", colspan: "4" }, `${v.name}, ${v.role}`)));
      for (const { variant, entry } of v.cells) {
        const [reason, median, first, retry] = entry;
        const used = reason === "retry" ? retry : first;
        tbody.append(el("tr", {},
          el("th", { scope: "row" }, el("code", {}, variant)),
          el("td", {}, ATTEMPT[reason]),
          el("td", { class: "num nowrap", "data-evidence": "measurement" }, median !== null ? ms(median) : "not used"),
          el("td", { class: "runs", "data-evidence": "measurement" }, used ? used.map((n) => ms(n).replace(" ms", "")).join(", ") : "none")));
      }
    }
    const dir = this.data.cell_path.split("{tier}")[0];
    return el("table", { class: "runs-table" },
      el("caption", {}, "Timed runs in milliseconds, in the order they ran, and the attempt the analysis used. Each cell is the file ",
        el("code", {}, `${dir}<tier>/${sel.program}/<cell>.json`), ", and a retry is the same name with .retry before .json."),
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Cell"), el("th", { scope: "col" }, "Attempt"), el("th", { scope: "col", class: "num" }, "Median"), el("th", { scope: "col" }, "Timed runs (ms)"))),
      tbody);
  }

  private showStep(step: number, animate: boolean): void {
    const nodes = [...this.els.bars.querySelectorAll<HTMLElement>("[data-step]"), ...this.els.derivation.querySelectorAll<HTMLElement>("[data-step]")];
    for (const n of nodes) {
      const s = Number(n.dataset.step);
      n.classList.toggle("is-future", s > step);
      n.classList.toggle("is-now", s === step && this.playback.state !== "complete");
      if (animate && s === step) {
        const frames = n.classList.contains("seg") ? [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }] : [{ opacity: 0.35 }, { opacity: 1 }];
        n.animate(frames, { duration: 600, easing: EASE });
      }
    }
  }

  private showState(state: PlayState, step: number): void {
    const { play, prev, next, playstate } = this.els;
    const usable = this.sel ? this.data.cases[`${this.sel.engine}/${this.sel.monitor}`][this.sel.program].log_k !== null : true;
    play.innerHTML = state === "playing" ? `${icon("pause")}<span>Pause</span>` : state === "paused" ? `${icon("play")}<span>Resume</span>` : `${icon("play")}<span>Play the steps</span>`;
    prev.disabled = !usable || step <= 1;
    next.disabled = !usable || step >= STEPS;
    if (!usable) { playstate.textContent = "This program is not in this cell, so there is no k to step through."; return; }
    const of = `step ${step} of ${STEPS}`;
    playstate.textContent = state === "playing" ? `Playing ${of}.` : state === "paused" ? `Paused at ${of}.` : state === "done" ? `Shown up to ${of}, the last.`
      : reducedMotion.matches ? "All steps shown. Use the step buttons to go through them one at a time." : "All steps shown. Play replays them one at a time.";
    if (state === "complete") for (const n of this.els.derivation.querySelectorAll(".is-now")) n.classList.remove("is-now");
  }
}

import type { StudyData } from "./data";
import { el, ratio } from "./format";
import type { Selection } from "./state";

// One log axis for every lane; 0.04 to 5 holds every program's k in both runs (smallest 0.052, largest 3.64).
const LO = Math.log(0.04);
const HI = Math.log(5);
const TICKS = [0.05, 0.1, 0.25, 0.5, 1, 2, 4];
const MAJOR = new Set([0.1, 1, 4]);
const W = 1000;
const H = 40;
const SVG = "http://www.w3.org/2000/svg";

export const xOf = (k: number): number => ((Math.log(k) - LO) / (HI - LO)) * W;
const pct = (k: number): string => `${(xOf(k) / W) * 100}%`;

function line(cls: string, x1: number, y1: number, x2: number, y2: number): SVGLineElement {
  const l = document.createElementNS(SVG, "line");
  l.setAttribute("class", cls);
  l.setAttribute("x1", String(x1));
  l.setAttribute("y1", String(y1));
  l.setAttribute("x2", String(x2));
  l.setAttribute("y2", String(y2));
  return l;
}

export function lanePlot(): SVGSVGElement {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  return svg;
}

// Draws one lane: the tie band and spine, one tick per program, the cell's K and interval, and the selected program.
export function drawLane(svg: SVGSVGElement, data: StudyData, cell: string, rerun: boolean, program: string): void {
  const info = data.cells[cell];
  const run = rerun ? info.rerun : info.first;
  svg.replaceChildren();
  const band = document.createElementNS(SVG, "rect");
  band.setAttribute("class", "band");
  band.setAttribute("x", String(xOf(0.8)));
  band.setAttribute("width", String(xOf(1.25) - xOf(0.8)));
  band.setAttribute("y", "0");
  band.setAttribute("height", String(H));
  svg.append(band, line("band-edge", xOf(0.8), 0, xOf(0.8), H), line("band-edge", xOf(1.25), 0, xOf(1.25), H));
  for (const t of TICKS) if (t !== 1) svg.append(line("grid", xOf(t), 0, xOf(t), H));
  svg.append(line("spine", xOf(1), 0, xOf(1), H));
  const vals = laneValues(data, cell, rerun);
  for (const [p, v] of Object.entries(vals)) {
    const x = xOf(Math.exp(v));
    const move = rerun ? "rerun" : data.cases[cell][p].move;
    const short = move === "noise";
    svg.append(line(`tick t-${move}`, x, short ? 15 : 8, x, short ? 25 : 32));
  }
  svg.append(line("ci", xOf(run.ci95[0]), 37, xOf(run.ci95[1]), 37));
  svg.append(line("ci", xOf(run.ci95[0]), 34, xOf(run.ci95[0]), 40));
  svg.append(line("ci", xOf(run.ci95[1]), 34, xOf(run.ci95[1]), 40));
  svg.append(line("kbar", xOf(run.K), 1, xOf(run.K), 39));
  if (vals[program] !== undefined) {
    const x = xOf(Math.exp(vals[program]));
    svg.append(line("sel-halo", x, 0, x, H), line("sel", x, 0, x, H));
  }
}

export function laneValues(data: StudyData, cell: string, rerun: boolean): Record<string, number> {
  const out: Record<string, number> = {};
  for (const [p, row] of Object.entries(data.cases[cell])) {
    const v = rerun ? row.rerun_log_k : row.log_k;
    if (v !== null) out[p] = v;
  }
  return out;
}

export function axisRow(): HTMLElement {
  const axis = el("div", { class: "lane-plot axis", "aria-hidden": "true" });
  for (const t of TICKS) axis.append(el("span", { class: MAJOR.has(t) ? "tick-label major" : "tick-label", style: `left: ${pct(t)}` }, String(t)));
  return el("div", { class: "lane axis-row" }, el("div", { class: "lane-head" }), axis, el("div", { class: "lane-result" }));
}

export class Lanes {
  private lanes = new Map<string, { root: HTMLElement; svg: SVGSVGElement; result: HTMLElement }>();

  constructor(root: HTMLElement, private data: StudyData, private note: HTMLElement, onPick: (cell: string, program: string) => void, private getSel: () => Selection) {
    for (const eng of data.engines) {
      const group = el("div", { class: "lane-group" }, el("p", { class: "lane-group-title" }, `${eng.name}, ${data.tier_names[eng.base]} to ${data.tier_names[eng.opt]}`));
      for (const mon of data.monitors) {
        const cell = `${eng.id}/${mon.id}`;
        const svg = lanePlot();
        const plot = el("div", { class: "lane-plot" });
        plot.append(svg);
        const result = el("div", { class: "lane-result" });
        const lane = el("div", { class: "lane", "data-cell": cell },
          el("div", { class: "lane-head" }, el("span", { class: "lane-name" }, mon.id), el("span", { class: "lane-class" }, mon.class)),
          plot, result);
        plot.addEventListener("click", (e) => {
          const rect = plot.getBoundingClientRect();
          const f = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          const program = this.nearest(cell, LO + f * (HI - LO));
          if (program) onPick(cell, program);
        });
        group.append(lane);
        this.lanes.set(cell, { root: lane, svg, result });
      }
      root.append(group);
    }
    root.append(axisRow());
  }

  private values(cell: string): Record<string, number> {
    return laneValues(this.data, cell, this.getSel().run === "rerun");
  }

  private nearest(cell: string, logK: number): string | null {
    let best: string | null = null;
    let gap = Infinity;
    for (const [p, v] of Object.entries(this.values(cell))) {
      if (Math.abs(v - logK) < gap) { gap = Math.abs(v - logK); best = p; }
    }
    return best;
  }

  render(): void {
    const sel = this.getSel();
    const rerun = sel.run === "rerun";
    for (const [cell, lane] of this.lanes) {
      const selected = cell === `${sel.engine}/${sel.monitor}`;
      lane.root.classList.toggle("is-current", selected);
      if (selected) lane.root.setAttribute("aria-current", "true");
      else lane.root.removeAttribute("aria-current");
      drawLane(lane.svg, this.data, cell, rerun, sel.program);
      lane.result.replaceChildren(...this.result(cell, rerun));
    }
    this.note.textContent = rerun
      ? "Clean rerun: ticks show the rerun's k in ink, without a noise class, because the rerun's raw timing cells stay with the private rerun copy. Its K, interval and counts come from the rerun's analysis file, results/rerun-1/analysis.json."
      : "First run: each tick is one program. Short grey ticks are programs whose k could fall on either side of 1 within the run-to-run spread of their timed runs.";
  }

  private result(cell: string, rerun: boolean): Node[] {
    const info = this.data.cells[cell];
    const run = rerun ? info.rerun : info.first;
    const label = el("span", { class: `lane-label label-${run.label}` }, run.label);
    if (!rerun) {
      const [, k] = info.shown.K;
      const [[, lo], [, hi]] = info.shown.ci;
      const parts: Node[] = [label, el("span", { class: "lane-k" }, `K ${k} (${lo} to ${hi})`)];
      if (!info.label_matched) parts.push(el("span", { class: "nonmatch" }, "The clean rerun did not match."));
      return parts;
    }
    return [label, el("span", { class: "lane-k", "data-evidence": "rerun" }, `K ${ratio(run.K)} (${ratio(run.ci95[0])} to ${ratio(run.ci95[1])})`)];
  }
}

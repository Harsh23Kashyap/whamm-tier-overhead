import type { StudyData } from "./data";
import { bars, CaseSheet, engineOf } from "./casesheet";
import { fillClaims, openClaimLinks, renderEvidence } from "./claims";
import { caseRecord, downloadJson } from "./export";
import { el, kOf, moveText, ratio } from "./format";
import { axisRow, drawLane, Lanes, lanePlot } from "./lanes";
import { initialSelection, saveSelection, type Selection } from "./state";
import { ProgramTable } from "./table";

const $ = <T extends HTMLElement>(id: string): T => {
  const node = document.getElementById(id);
  if (!node) throw new Error(`#${id} is missing from the page`);
  return node as T;
};

export class App {
  private sel: Selection;
  private lanes: Lanes;
  private sheet: CaseSheet;
  private table: ProgramTable;

  constructor(private data: StudyData) {
    this.sel = initialSelection(data);
    fillClaims(data, document);
    renderEvidence(data, $("evidence-list"));
    openClaimLinks();
    this.savedCase();
    this.resultsTable();
    this.dataFacts();
    this.controls();
    this.lanes = new Lanes($("lanes"), data, $("lane-note"), (cell, program) => {
      const [engine, monitor] = cell.split("/");
      this.select({ engine: engine as Selection["engine"], monitor, program });
    }, () => this.sel);
    this.sheet = new CaseSheet(data, {
      title: $("case-title"), status: $("case-status"), bars: $("case-bars"), derivation: $("derivation"),
      play: $("play"), reset: $("reset"), prev: $("step-prev"), next: $("step-next"), playstate: $("playstate"),
      compare: $("compare"), runs: $("runs-table"), exportBtn: $("export"),
    });
    this.table = new ProgramTable(data, {
      table: $("program-table"), empty: $("table-empty"), input: $("program-filter"), clear: $("filter-clear"),
      sortProgram: $("sort-program"), sortK: $("sort-k"), thProgram: $("th-program"), thK: $("th-k"),
    }, () => this.sel, (program) => this.select({ program }));
    $("export").addEventListener("click", () => {
      const s = this.sel;
      downloadJson(`case-${s.engine}-${s.monitor}-${s.program}.json`, caseRecord(data, s));
    });
    this.render();
  }

  private select(change: Partial<Selection>): void {
    this.sel = { ...this.sel, ...change };
    saveSelection(this.sel);
    this.render();
  }

  private render(): void {
    for (const b of document.querySelectorAll<HTMLButtonElement>("#controls button")) {
      const on = (b.dataset.engine && b.dataset.engine === this.sel.engine) || (b.dataset.monitor && b.dataset.monitor === this.sel.monitor) || (b.dataset.run && b.dataset.run === this.sel.run);
      b.setAttribute("aria-pressed", String(Boolean(on)));
    }
    this.lanes.render();
    this.sheet.render(this.sel);
    this.table.render();
  }

  private controls(): void {
    const seg = (attrs: Record<string, string>, main: string, sub?: string) =>
      el("button", { type: "button", class: "segment", ...attrs }, el("span", { class: "seg-main" }, main), sub ? el("span", { class: "seg-sub" }, sub) : null);
    $("engine-buttons").append(...this.data.engines.map((e) => seg({ "data-engine": e.id }, e.name, `${this.data.tier_names[e.base]} to ${this.data.tier_names[e.opt]}`)));
    $("monitor-buttons").append(...this.data.monitors.map((m) => seg({ "data-monitor": m.id }, m.id, m.class)));
    $("run-buttons").append(seg({ "data-run": "first" }, "First run"), seg({ "data-run": "rerun" }, "Clean rerun"));
    $("controls").addEventListener("click", (e) => {
      const b = (e.target as Element | null)?.closest<HTMLButtonElement>("button.segment");
      if (!b) return;
      if (b.dataset.engine) this.select({ engine: b.dataset.engine as Selection["engine"] });
      if (b.dataset.monitor) this.select({ monitor: b.dataset.monitor });
      if (b.dataset.run) this.select({ run: b.dataset.run as Selection["run"] });
    });
  }

  private savedCase(): void {
    const d = this.data.default_case;
    const cell = `${d.engine}/${d.monitor}`;
    const eng = engineOf(this.data, d.engine);
    const row = this.data.cases[cell][d.program];
    const k = kOf(row.log_k);
    const info = this.data.cells[cell];
    const svg = lanePlot();
    drawLane(svg, this.data, cell, false, d.program);
    const plot = el("div", { class: "lane-plot static" });
    plot.append(svg);
    const [, K] = info.shown.K;
    const [[, lo], [, hi]] = info.shown.ci;
    $("saved-case-title").replaceChildren("Saved case: ", el("code", {}, d.program), ` under ${eng.name} with ${d.monitor}`);
    $("saved-case-body").replaceChildren(
      bars(this.data, d),
      el("p", { class: "saved-k" }, el("span", { class: `case-k move-${row.move}`, "data-evidence": "measurement" }, `k ${ratio(k)}`), ` ${moveText(row.move)}`),
      el("div", { class: "mini-lane" },
        el("p", { class: "mini-lane-title" }, el("code", {}, d.program), ` among the usable programs of the ${eng.name} ${d.monitor} cell, whose K is ${K} (${lo} to ${hi})`),
        el("div", { class: "lanes mini" }, el("div", { class: "lane" }, el("div", { class: "lane-head" }), plot, el("div", { class: "lane-result" })), axisRow())),
      el("p", { class: "fine" }, `This is ${d.rule}. Times are medians of the timed runs of the call to _start alone, after compilation.`));
  }

  private resultsTable(): void {
    const tbody = ($("results-table") as HTMLTableElement).tBodies[0];
    for (const eng of this.data.engines) {
      for (const m of this.data.monitors) {
        const info = this.data.cells[`${eng.id}/${m.id}`];
        const [, k] = info.shown.K;
        const [[, lo], [, hi]] = info.shown.ci;
        const rerun = info.label_matched
          ? el("td", {}, "same label")
          : el("td", { class: "nonmatch" }, `The clean rerun did not match: ${info.rerun.label}, K ${info.shown.rerun_K?.[1]} (${info.shown.rerun_ci?.[0][1]} to ${info.shown.rerun_ci?.[1][1]})`);
        tbody.append(el("tr", {},
          el("th", { scope: "row" }, eng.name),
          el("td", {}, el("code", {}, m.id)),
          el("td", { class: "num" }, k),
          el("td", {}, `${lo} to ${hi}`),
          el("td", {}, el("span", { class: `lane-label label-${info.first.label}` }, info.label_matched ? info.first.label : `${info.first.label}, first run only`)),
          rerun));
      }
    }
  }

  private dataFacts(): void {
    const sources = el("ul", { class: "pointers" });
    for (const [file, sha] of Object.entries(this.data.sources)) sources.append(el("li", {}, el("code", { "data-pointer": "" }, file), " ", el("code", { class: "hash", "data-pointer": "" }, sha)));
    $("data-facts").replaceChildren(
      el("p", {}, "Every number in the inspector comes from one file, ", el("code", {}, "data.json"), ", written by ", el("code", {}, "website/build/project_data.py"), " from the validated results. It refuses to run if a validation did not pass or a validated file changed, and ", el("code", {}, "website/build/check_projection.py"), " recomputes every value in it from the raw timing cells without importing the code that produced them."),
      el("p", {}, "Data file sha256: ", el("code", { class: "hash", "data-pointer": "" }, this.data.data_sha256), ". Package version ", el("code", { "data-pointer": "" }, this.data.package_version), "."),
      el("p", {}, "Files it was built from, with their sha256:"),
      sources,
      el("p", {}, "To check a downloaded case record from the package folder: ", el("code", {}, "python3 website/tools/check_case_record.py <record.json> --data website/dist/data.json --package ."), "."));
  }
}

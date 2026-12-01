import type { StudyData } from "./data";
import { el, kOf, ratio } from "./format";
import type { Selection } from "./state";

type SortKey = "cohort" | "program" | "k";

const MOVE_WORD: Record<string, string> = { lower: "lower", higher: "higher", noise: "within noise" };

export class ProgramTable {
  private sort: SortKey = "cohort";
  private filter = "";

  constructor(private data: StudyData, private els: { table: HTMLTableElement; empty: HTMLElement; input: HTMLInputElement; clear: HTMLButtonElement; sortProgram: HTMLButtonElement; sortK: HTMLButtonElement; thProgram: HTMLElement; thK: HTMLElement }, private getSel: () => Selection, private onPick: (program: string) => void) {
    els.input.addEventListener("input", () => { this.filter = els.input.value.trim().toLowerCase(); this.render(); });
    els.clear.addEventListener("click", () => { els.input.value = ""; this.filter = ""; this.render(); els.input.focus(); });
    els.sortProgram.addEventListener("click", () => { this.sort = this.sort === "program" ? "cohort" : "program"; this.render(); });
    els.sortK.addEventListener("click", () => { this.sort = this.sort === "k" ? "cohort" : "k"; this.render(); });
    els.table.addEventListener("click", (e) => {
      const b = (e.target as Element | null)?.closest<HTMLButtonElement>("button.pick");
      if (b?.dataset.program) this.onPick(b.dataset.program);
    });
  }

  render(): void {
    const sel = this.getSel();
    const cell = `${sel.engine}/${sel.monitor}`;
    const rows = this.data.cases[cell];
    let programs = this.data.programs.filter((p) => p.includes(this.filter));
    if (this.sort === "program") programs = [...programs].sort();
    if (this.sort === "k") programs = [...programs].sort((a, b) => (rows[a].log_k ?? Infinity) - (rows[b].log_k ?? Infinity));
    const tbody = this.els.table.tBodies[0];
    tbody.replaceChildren(...programs.map((p) => {
      const r = rows[p];
      const k = kOf(r.log_k);
      const rk = kOf(r.rerun_log_k);
      const picked = p === sel.program;
      const tr = el("tr", { class: picked ? "is-selected" : "" },
        el("th", { scope: "row" }, el("button", { type: "button", class: "pick", "data-program": p, "aria-pressed": String(picked) }, el("code", {}, p), picked ? el("span", { class: "visually-hidden" }, ", selected") : null)),
        el("td", { class: "num", "data-evidence": "measurement" }, k === null ? "none" : ratio(k)),
        el("td", {}, r.move ? el("span", { class: `move move-${r.move}` }, MOVE_WORD[r.move]) : el("span", { class: "move" }, "not in the cell")),
        el("td", { class: "num", "data-evidence": "measurement" }, rk === null ? "not in the cell" : ratio(rk)));
      return tr;
    }));
    this.els.empty.hidden = programs.length > 0;
    this.els.empty.textContent = programs.length ? "" : `No program name contains "${this.els.input.value.trim()}".`;
    this.els.clear.disabled = this.filter === "";
    this.els.thProgram.setAttribute("aria-sort", this.sort === "program" ? "ascending" : "none");
    this.els.thK.setAttribute("aria-sort", this.sort === "k" ? "ascending" : "none");
  }
}

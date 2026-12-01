import type { StudyData } from "./data";
import { tierViews } from "./casesheet";
import type { Selection } from "./state";

// A case record carries the saved runs it rests on, so tools/check_case_record.py can recompute every derived value from them.
export function caseRecord(data: StudyData, sel: Selection): object {
  const cell = `${sel.engine}/${sel.monitor}`;
  const row = data.cases[cell][sel.program];
  const info = data.cells[cell];
  const control = data.control[cell]?.[sel.program] ?? null;
  const tiers = tierViews(data, sel).map((v) => ({
    tier: v.tier,
    role: v.role,
    cells: v.cells.map(({ variant, entry }) => ({
      variant,
      file: data.cell_path.replace("{tier}", v.tier).replace("{program}", sel.program).replace("{variant}", variant),
      retry_file: entry[3] ? data.retry_path.replace("{tier}", v.tier).replace("{program}", sel.program).replace("{variant}", variant) : null,
      attempt: entry[0],
      median_ns: entry[1],
      first_runs_ns: entry[2],
      retry_runs_ns: entry[3],
    })),
    tu_ns: v.tu,
    t_ns: v.t,
    ro: v.ro,
  }));
  const claimIds = ["C2", "C27", "C28", ...info.claims, ...(control ? ["C20", "C8", "C9"] : [])];
  return {
    schema: 1,
    kind: "case-record",
    package_version: data.package_version,
    data_sha256: data.data_sha256,
    claim_ids: claimIds,
    exported_at: new Date().toISOString(),
    case: { engine: sel.engine, monitor: sel.monitor, program: sel.program, run: "first" },
    rules: { runs: data.settings.runs, spread_limit: data.settings.spread_limit, ro_floor: data.settings.ro_floor, g_floor: data.settings.g_floor },
    tiers,
    derived: { log_k: row.log_k, k: row.log_k === null ? null : Math.exp(row.log_k), envelope: row.envelope, move: row.move, excluded: row.excluded },
    control: control && { log_k_min: control.log_k_min, excluded_min: control.excluded_min, log_g: control.log_g },
    cell: { first: info.first, clean_rerun: info.rerun, label_matched: info.label_matched },
    clean_rerun: { log_k: row.rerun_log_k, excluded: row.rerun_excluded, note: "the rerun's raw timing cells are not public; its per-program k comes from results/rerun-1/analysis.json" },
  };
}

export function downloadJson(filename: string, payload: object): void {
  const blob = new Blob([JSON.stringify(payload, null, 1)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

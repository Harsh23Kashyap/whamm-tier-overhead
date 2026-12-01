// public/data.json is written by build/project_data.py from validated results only.
export type Reason = "ok" | "retry" | "noisy" | "failed" | "missing";
export type Move = "lower" | "higher" | "noise";
export type RunEntry = [Reason, number | null, number[] | null, number[] | null];

export interface Claim {
  id: string;
  text: string;
  display_values: string[];
  label: string;
  placement: string[];
  rerun: string;
  evidence: string[];
  affected: boolean;
  methods_only: boolean;
}

export interface Engine { id: "v8" | "wasmtime"; name: string; base: string; opt: string }

export interface CellRun {
  K: number;
  ci95: [number, number];
  n: number;
  label: string;
  reason: string;
  discordant: [number, number];
  sign_test_p: number;
}

export interface Cell {
  first: CellRun;
  rerun: CellRun;
  shown: { K: [string, string]; ci: [string, string][]; rerun_K?: [string, string]; rerun_ci?: [string, string][] };
  claims: string[];
  label_matched: boolean;
}

export interface CaseRow {
  ro_base: number | null;
  ro_opt: number | null;
  log_k: number | null;
  envelope: [number, number] | null;
  move: Move | null;
  excluded: string | null;
  rerun_log_k: number | null;
  rerun_excluded: string | null;
}

export interface ControlRow {
  log_k_min: number | null;
  excluded_min: string | null;
  log_g: Record<string, number | null>;
}

export interface StudyData {
  schema: number;
  package_version: string;
  data_sha256: string;
  sources: Record<string, string>;
  claims: Claim[];
  engines: Engine[];
  tier_names: Record<string, string>;
  monitors: { id: string; class: string }[];
  programs: string[];
  variants: string[];
  cell_path: string;
  retry_path: string;
  settings: Record<string, number>;
  cells: Record<string, Cell>;
  runs: Record<string, Record<string, RunEntry[]>>;
  tu: Record<string, Record<string, number | null>>;
  cases: Record<string, Record<string, CaseRow>>;
  control: Record<string, Record<string, ControlRow>>;
  default_case: { engine: Engine["id"]; monitor: string; program: string; rule: string };
}

export class DataError extends Error {}

function check(data: StudyData): void {
  const fail = (what: string) => { throw new DataError(`the saved results are incomplete (${what})`); };
  if (data.schema !== 1) fail("unknown schema");
  if (!Array.isArray(data.claims) || data.claims.length === 0) fail("no claims");
  if (!Array.isArray(data.programs) || data.programs.length === 0) fail("no programs");
  if (!Array.isArray(data.engines) || data.engines.length !== 2) fail("engines");
  for (const e of data.engines) {
    for (const m of data.monitors) {
      const key = `${e.id}/${m.id}`;
      if (!data.cells?.[key] || !data.cases?.[key]) fail(key);
      for (const p of data.programs) if (!data.cases[key][p]) fail(`${key} ${p}`);
    }
    for (const t of [e.base, e.opt]) {
      for (const p of data.programs) if (data.runs?.[t]?.[p]?.length !== data.variants.length) fail(`${t} ${p}`);
    }
  }
  if (!data.programs.includes(data.default_case?.program)) fail("default case");
}

export async function loadData(): Promise<StudyData> {
  let res: Response;
  try {
    res = await fetch(new URL("data.json", document.baseURI), { cache: "no-store" });
  } catch {
    throw new DataError("the request did not reach the server");
  }
  if (!res.ok) throw new DataError(`the server answered ${res.status}`);
  let data: StudyData;
  try {
    data = (await res.json()) as StudyData;
  } catch {
    throw new DataError("the file is not valid JSON");
  }
  check(data);
  return data;
}

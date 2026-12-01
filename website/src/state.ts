import type { StudyData } from "./data";
import { readPrefs, writePrefs } from "./prefs";

export interface Selection {
  engine: "v8" | "wasmtime";
  monitor: string;
  run: "first" | "rerun";
  program: string;
}

export const PREFS_KEY = "wasm-tiers-inspector";

// Saved preferences are only a hint: anything that does not name a real engine, monitor, run or program falls back to the default case.
export function initialSelection(data: StudyData): Selection {
  const d = data.default_case;
  const fallback: Selection = { engine: d.engine, monitor: d.monitor, run: "first", program: d.program };
  const saved = readPrefs<Partial<Selection>>(PREFS_KEY, {});
  return {
    engine: data.engines.some((e) => e.id === saved.engine) ? (saved.engine as Selection["engine"]) : fallback.engine,
    monitor: data.monitors.some((m) => m.id === saved.monitor) ? (saved.monitor as string) : fallback.monitor,
    run: saved.run === "rerun" ? "rerun" : "first",
    program: typeof saved.program === "string" && data.programs.includes(saved.program) ? saved.program : fallback.program,
  };
}

export function saveSelection(sel: Selection): void {
  writePrefs(PREFS_KEY, sel);
}

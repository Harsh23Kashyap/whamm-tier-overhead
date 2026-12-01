// Display formats for saved measurements. Claim numbers are never formatted here: they are shown as written in claims.json.
export function ms(ns: number | null | undefined): string {
  if (ns === null || ns === undefined) return "none";
  const v = ns / 1e6;
  const digits = v >= 100 ? 1 : v >= 10 ? 2 : v >= 1 ? 3 : 4;
  return `${v.toFixed(digits)} ms`;
}

export function ratio(x: number | null | undefined, digits = 3): string {
  return x === null || x === undefined ? "none" : x.toFixed(digits);
}

export function kOf(logK: number | null | undefined): number | null {
  return logK === null || logK === undefined ? null : Math.exp(logK);
}

export function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

export function moveText(move: string | null): string {
  if (move === "lower") return "lower beyond run-to-run noise";
  if (move === "higher") return "higher beyond run-to-run noise";
  if (move === "noise") return "within run-to-run noise";
  return "not in this cell";
}

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Record<string, string> = {}, ...children: (Node | string | null)[]): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const c of children) if (c !== null) node.append(c);
  return node;
}

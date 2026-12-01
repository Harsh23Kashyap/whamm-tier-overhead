import { DataError, type Claim, type StudyData } from "./data";
import { el } from "./format";

const NUMBER = /(?<![\w.#-])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?%?(?![\w-])/g;

function tokens(text: string): string[] {
  return [...text.matchAll(NUMBER)].map((m) => (m[2] ? `${m[1].replace(/,/g, "")}.${m[2]}` : m[1].replace(/,/g, "")));
}

// The rerun note of a claim is shown only up to its first colon or semicolon, and only when every number in that part is one of the claim's own display values.
export function rerunStatus(c: Claim): string {
  const head = c.rerun.split(/[:;]/)[0].trim();
  const own = new Set(c.display_values.flatMap(tokens));
  return tokens(head).every((t) => own.has(t)) ? head : "described in CLAIMS.md";
}

function block(c: Claim): DocumentFragment {
  const frag = document.createDocumentFragment();
  const meta = el("p", { class: "claim-meta" }, el("a", { class: "ev-label", href: "#evidence-labels" }, c.label), " ", el("a", { class: "claim-id", href: `#claim-${c.id}` }, c.id));
  if (c.affected) meta.append(" ", el("span", { class: "nonmatch" }, "The clean rerun did not match."));
  frag.append(el("p", { class: "claim-text" }, c.text), meta);
  return frag;
}

export function fillClaims(data: StudyData, root: ParentNode): void {
  const byId = new Map(data.claims.map((c) => [c.id, c]));
  root.querySelectorAll<HTMLElement>("[data-claim]").forEach((slot) => {
    const c = byId.get(slot.dataset.claim ?? "");
    if (!c) throw new DataError(`claim ${slot.dataset.claim} is missing`);
    slot.replaceChildren(block(c));
  });
}

export function renderEvidence(data: StudyData, root: HTMLElement): void {
  const items = data.claims.map((c) => {
    const pointers = el("ul", { class: "pointers" });
    for (const p of c.evidence) pointers.append(el("li", {}, el("code", { "data-pointer": "" }, p)));
    return el("article", { class: "evidence-item", id: `claim-${c.id}` },
      el("h3", {}, `${c.id}, `, el("span", { class: "ev-label" }, c.label)),
      el("p", {}, c.text),
      el("p", { class: "claim-meta" }, `Clean rerun: ${rerunStatus(c)}.`, c.affected ? " Listed as affected in the rerun disposition, so not labelled fresh reproduced." : ""),
      pointers);
  });
  root.replaceChildren(...items);
}

// Links to a claim's entry open the evidence drawer that holds it.
export function openClaimLinks(): void {
  document.addEventListener("click", (e) => {
    const a = (e.target as Element | null)?.closest<HTMLAnchorElement>('a[href^="#claim-"], a[href="#evidence-labels"]');
    if (!a) return;
    const target = document.getElementById(a.getAttribute("href")!.slice(1));
    const drawer = target?.closest("details");
    if (drawer && !drawer.open) drawer.open = true;
  });
}

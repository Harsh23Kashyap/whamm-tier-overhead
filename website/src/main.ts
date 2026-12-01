import "./fonts.css";
import "./base.css";
import "./styles.css";
import { App } from "./app";
import { DataError, loadData } from "./data";

const status = document.querySelector<HTMLElement>("#status")!;
const errorBox = document.querySelector<HTMLElement>("#error")!;
const reason = document.querySelector<HTMLElement>("#error-reason")!;
const root = document.querySelector<HTMLElement>("#app")!;
const firstScreen = ["#finding-claims", "#saved-case"].map((sel) => document.querySelector<HTMLElement>(sel)!);
let started = false;

async function start(): Promise<void> {
  status.setAttribute("aria-busy", "true");
  status.textContent = "Loading saved results";
  errorBox.hidden = true;
  try {
    const data = await loadData();
    if (!started) {
      new App(data);
      started = true;
    }
    for (const el of [...firstScreen, root]) el.hidden = false;
    root.setAttribute("data-ready", "");
    status.setAttribute("aria-busy", "false");
    status.textContent = "Saved results loaded. The page replays them and runs nothing in your browser.";
    if (location.hash.length > 1) document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView();
  } catch (err) {
    status.setAttribute("aria-busy", "false");
    status.textContent = "";
    reason.textContent = err instanceof DataError ? err.message : "the page could not draw them";
    errorBox.hidden = false;
    if (!(err instanceof DataError)) console.warn(err);
  }
}

document.querySelector("#retry")!.addEventListener("click", () => void start());
void start();

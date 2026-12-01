// Finite, user-started stepping through a fixed number of steps. It pauses when the tab is hidden and never resumes by itself.
export const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

export type PlayState = "complete" | "playing" | "paused" | "done";

export class Playback {
  private timer: number | undefined;
  step: number;
  state: PlayState = "complete";

  constructor(private steps: number, private intervalMs: number, private onStep: (step: number, animate: boolean) => void, private onState: (state: PlayState, step: number) => void) {
    this.step = steps;
    document.addEventListener("visibilitychange", () => { if (document.hidden) this.pause(); });
  }

  toggle(): void {
    if (this.state === "playing") this.pause();
    else this.play();
  }

  play(): void {
    if (reducedMotion.matches) { this.go(this.steps, "complete", false); return; }
    if (this.state === "complete" || this.state === "done") this.go(1, "playing", true);
    else this.set("playing");
    this.timer = window.setInterval(() => {
      if (this.step >= this.steps) { this.stop("done"); return; }
      this.go(this.step + 1, this.step + 1 >= this.steps ? "done" : "playing", true);
      if (this.state === "done") this.stop("done");
    }, this.intervalMs);
  }

  pause(): void {
    if (this.state !== "playing") return;
    this.stop("paused");
  }

  reset(): void {
    this.stop("paused");
    this.go(1, "paused", false);
  }

  stepBy(delta: number): void {
    this.stop("paused");
    const next = Math.max(1, Math.min(this.steps, this.step + delta));
    this.go(next, next === this.steps ? "done" : "paused", !reducedMotion.matches && delta > 0);
  }

  showAll(): void {
    this.stop("complete");
    this.go(this.steps, "complete", false);
  }

  private go(step: number, state: PlayState, animate: boolean): void {
    this.step = step;
    this.state = state;
    this.onStep(step, animate);
    this.onState(state, step);
  }

  private set(state: PlayState): void {
    this.state = state;
    this.onState(state, this.step);
  }

  private stop(state: PlayState): void {
    if (this.timer !== undefined) window.clearInterval(this.timer);
    this.timer = undefined;
    if (this.state !== state) this.set(state);
  }
}

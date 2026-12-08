import type { GazeSample } from '../input/GazeProvider';

export interface FilteredGaze {
  raw: GazeSample | null;
  filtered: GazeSample | null;
  speed: number;
}

/**
 * Time-adaptive low-pass filter. Smaller tau when gaze moves quickly.
 */
export class GazeFilter {
  private filtered: GazeSample | null = null;
  private lastTs: number | null = null;

  constructor(private tauMs = 40) {}

  setTau(tauMs: number): void {
    this.tauMs = tauMs;
  }

  reset(): void {
    this.filtered = null;
    this.lastTs = null;
  }

  push(raw: GazeSample | null): FilteredGaze {
    if (!raw || !raw.valid) {
      return { raw, filtered: this.filtered, speed: 0 };
    }

    if (!this.filtered || this.lastTs === null) {
      this.filtered = { ...raw };
      this.lastTs = raw.timestampMs;
      return { raw, filtered: this.filtered, speed: 0 };
    }

    const dt = Math.max(0, raw.timestampMs - this.lastTs);
    const dx = raw.x - this.filtered.x;
    const dy = raw.y - this.filtered.y;
    const speed = Math.hypot(dx, dy) / Math.max(dt, 1e-3);
    const adaptiveTau = speed > 0.002 ? this.tauMs * 0.45 : this.tauMs;
    const alpha = 1 - Math.exp(-dt / Math.max(adaptiveTau, 1));
    this.filtered = {
      ...raw,
      x: this.filtered.x + dx * alpha,
      y: this.filtered.y + dy * alpha,
    };
    this.lastTs = raw.timestampMs;
    return { raw, filtered: this.filtered, speed };
  }
}

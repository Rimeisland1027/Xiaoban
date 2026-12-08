import type { GazeProvider, GazeSample } from './GazeProvider';

export interface ReplayKey {
  t: number;
  x: number;
  y: number;
}

/** Deterministic looping gaze path for acceptance checks. */
export const DEFAULT_REPLAY: ReplayKey[] = [
  { t: 0, x: 0.5, y: 0.55 },
  { t: 900, x: 0.42, y: 0.42 },
  { t: 1600, x: 0.58, y: 0.48 },
  { t: 2400, x: 0.5, y: 0.5 },
  { t: 3200, x: 0.22, y: 0.36 },
  { t: 4200, x: 0.78, y: 0.3 },
  { t: 5200, x: 0.35, y: 0.28 },
  { t: 6200, x: 0.55, y: 0.52 },
  { t: 7200, x: 0.48, y: 0.58 },
  { t: 8200, x: 0.5, y: 0.55 },
];

export class ReplayGaze implements GazeProvider {
  readonly id = 'replay' as const;
  private startedAt = 0;
  private running = false;

  constructor(private readonly keys: ReplayKey[] = DEFAULT_REPLAY) {}

  async start(): Promise<void> {
    this.running = true;
    this.startedAt = performance.now();
  }

  async stop(): Promise<void> {
    this.running = false;
  }

  read(): GazeSample | null {
    if (!this.running || this.keys.length === 0) return null;
    const duration = this.keys[this.keys.length - 1]!.t;
    const elapsed = ((performance.now() - this.startedAt) % Math.max(duration, 1));
    const { x, y } = sampleReplay(this.keys, elapsed);
    return {
      x,
      y,
      timestampMs: performance.now(),
      confidence: 1,
      valid: true,
      source: 'replay',
    };
  }
}

export function sampleReplay(keys: ReplayKey[], t: number): { x: number; y: number } {
  if (keys.length === 1) return { x: keys[0]!.x, y: keys[0]!.y };
  let i = 0;
  while (i < keys.length - 1 && keys[i + 1]!.t < t) i += 1;
  const a = keys[i]!;
  const b = keys[Math.min(i + 1, keys.length - 1)]!;
  const span = Math.max(b.t - a.t, 1e-6);
  const u = Math.min(1, Math.max(0, (t - a.t) / span));
  const s = u * u * (3 - 2 * u);
  return {
    x: a.x + (b.x - a.x) * s,
    y: a.y + (b.y - a.y) * s,
  };
}

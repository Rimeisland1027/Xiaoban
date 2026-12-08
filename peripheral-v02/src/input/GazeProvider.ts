export type GazeSource = 'pointer' | 'touch' | 'webgazer' | 'replay' | 'landmarks';

export interface GazeSample {
  /** Canvas-local normalized coords, top-left origin, range [0,1]. */
  x: number;
  y: number;
  timestampMs: number;
  confidence: number | null;
  valid: boolean;
  source: GazeSource;
}

export interface GazeProvider {
  readonly id: GazeSource;
  start(): Promise<void>;
  stop(): Promise<void>;
  read(): GazeSample | null;
}

export function clientToCanvasNormalized(
  clientX: number,
  clientY: number,
  rect: DOMRectReadOnly,
): { x: number; y: number } {
  const x = (clientX - rect.left) / Math.max(rect.width, 1e-6);
  const y = (clientY - rect.top) / Math.max(rect.height, 1e-6);
  return {
    x: Math.min(1, Math.max(0, x)),
    y: Math.min(1, Math.max(0, y)),
  };
}

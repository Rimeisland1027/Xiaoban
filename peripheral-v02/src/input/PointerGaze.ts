import {
  clientToCanvasNormalized,
  type GazeProvider,
  type GazeSample,
} from './GazeProvider';

export class PointerGaze implements GazeProvider {
  readonly id = 'pointer' as const;
  private latest: GazeSample | null = null;
  private attached = false;

  constructor(private readonly canvas: HTMLCanvasElement) {}

  async start(): Promise<void> {
    if (this.attached) return;
    this.attached = true;
    this.canvas.addEventListener('pointermove', this.onPointer);
    this.canvas.addEventListener('pointerdown', this.onPointer);
  }

  async stop(): Promise<void> {
    if (!this.attached) return;
    this.attached = false;
    this.canvas.removeEventListener('pointermove', this.onPointer);
    this.canvas.removeEventListener('pointerdown', this.onPointer);
  }

  read(): GazeSample | null {
    return this.latest;
  }

  private readonly onPointer = (event: PointerEvent): void => {
    const rect = this.canvas.getBoundingClientRect();
    const { x, y } = clientToCanvasNormalized(event.clientX, event.clientY, rect);
    this.latest = {
      x,
      y,
      timestampMs: performance.now(),
      confidence: 1,
      valid: true,
      source: event.pointerType === 'touch' ? 'touch' : 'pointer',
    };
  };
}

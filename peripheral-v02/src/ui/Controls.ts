import type { QualityTier } from '../config';

export interface ControlValues {
  gazeSource: 'pointer' | 'replay';
  qualityTier: QualityTier;
  freezeWorld: boolean;
  showDebug: boolean;
  phoneBlur: number;
  depthBlur: number;
  peripheralBlur: number;
  r0: number;
  r1: number;
  phoneZoom: number;
}

export type ControlsListener = (values: ControlValues) => void;

export class Controls {
  private listeners = new Set<ControlsListener>();

  constructor(private readonly root: HTMLElement) {
    for (const id of [
      'gaze-source',
      'quality-tier',
      'freeze-world',
      'show-debug',
      'phone-blur',
      'depth-blur',
      'peripheral-blur',
      'r0',
      'r1',
      'phone-zoom',
    ]) {
      this.root.querySelector(`#${id}`)?.addEventListener('input', this.emit);
      this.root.querySelector(`#${id}`)?.addEventListener('change', this.emit);
    }
  }

  onChange(listener: ControlsListener): () => void {
    this.listeners.add(listener);
    listener(this.read());
    return () => this.listeners.delete(listener);
  }

  read(): ControlValues {
    return {
      gazeSource: (this.el<HTMLSelectElement>('gaze-source').value as 'pointer' | 'replay') || 'pointer',
      qualityTier: (this.el<HTMLSelectElement>('quality-tier').value as QualityTier) || 'standard',
      freezeWorld: this.el<HTMLInputElement>('freeze-world').checked,
      showDebug: this.el<HTMLInputElement>('show-debug').checked,
      phoneBlur: Number(this.el<HTMLInputElement>('phone-blur').value),
      depthBlur: Number(this.el<HTMLInputElement>('depth-blur').value),
      peripheralBlur: Number(this.el<HTMLInputElement>('peripheral-blur').value),
      r0: Number(this.el<HTMLInputElement>('r0').value),
      r1: Number(this.el<HTMLInputElement>('r1').value),
      phoneZoom: Number(this.el<HTMLInputElement>('phone-zoom').value),
    };
  }

  setMetrics(text: string): void {
    const metrics = this.root.querySelector('#metrics');
    if (metrics) metrics.textContent = text;
  }

  private readonly emit = (): void => {
    const values = this.read();
    for (const listener of this.listeners) listener(values);
  };

  private el<T extends HTMLElement>(id: string): T {
    const node = this.root.querySelector(`#${id}`);
    if (!node) throw new Error(`Missing control #${id}`);
    return node as T;
  }
}

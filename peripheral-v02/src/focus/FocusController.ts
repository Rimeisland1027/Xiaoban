import type { PrototypeConfig } from '../config';
import type { GazeSample } from '../input/GazeProvider';
import {
  expandQuad,
  insetQuad,
  pointInQuad,
  type PhoneScreenQuad,
} from './PhoneHitTest';

export type FocusMode =
  | 'PHONE_LOCKED'
  | 'REFOCUS_TO_WORLD'
  | 'WORLD_LOCKED'
  | 'REFOCUS_TO_PHONE'
  | 'TRACKING_LOST';

export interface FocusState {
  mode: FocusMode;
  nearFocus: number;
  onPhone: boolean;
  gazeX: number;
  gazeY: number;
}

export class FocusController {
  private mode: FocusMode = 'PHONE_LOCKED';
  private nearFocus = 1;
  private pendingPhone: boolean | null = null;
  private pendingSince = 0;
  private lastValidAt = 0;
  private gazeX = 0.5;
  private gazeY = 0.5;

  constructor(private config: PrototypeConfig) {}

  setConfig(config: PrototypeConfig): void {
    this.config = config;
  }

  getState(): FocusState {
    return {
      mode: this.mode,
      nearFocus: this.nearFocus,
      onPhone: this.nearFocus > 0.55,
      gazeX: this.gazeX,
      gazeY: this.gazeY,
    };
  }

  update(nowMs: number, gaze: GazeSample | null, phoneQuad: PhoneScreenQuad, dtMs: number): FocusState {
    if (!gaze || !gaze.valid) {
      if (nowMs - this.lastValidAt > 250) {
        this.mode = 'TRACKING_LOST';
        this.nearFocus = approach(this.nearFocus, 1, dtMs, this.config.focusTransitionMs);
      }
      return this.getState();
    }

    this.lastValidAt = nowMs;
    this.gazeX = gaze.x;
    this.gazeY = gaze.y;

    const enterQuad = insetQuad(phoneQuad, this.config.phoneEnterInset);
    const exitQuad = expandQuad(phoneQuad, this.config.phoneExitExpand);
    const insideEnter = pointInQuad(gaze, enterQuad);
    const insideExit = pointInQuad(gaze, exitQuad);

    const wantPhone =
      this.mode === 'PHONE_LOCKED' || this.mode === 'REFOCUS_TO_PHONE'
        ? insideExit
        : insideEnter;

    if (this.pendingPhone === null || this.pendingPhone !== wantPhone) {
      this.pendingPhone = wantPhone;
      this.pendingSince = nowMs;
    }

    const confirmMs = wantPhone ? this.config.enterConfirmMs : this.config.exitConfirmMs;
    const confirmed = nowMs - this.pendingSince >= confirmMs;

    if (confirmed) {
      if (wantPhone && this.nearFocus < 0.999) {
        this.mode = 'REFOCUS_TO_PHONE';
      } else if (wantPhone) {
        this.mode = 'PHONE_LOCKED';
      } else if (this.nearFocus > 0.001) {
        this.mode = 'REFOCUS_TO_WORLD';
      } else {
        this.mode = 'WORLD_LOCKED';
      }
    }

    const target = wantPhone && confirmed ? 1 : !wantPhone && confirmed ? 0 : this.nearFocus > 0.5 ? 1 : 0;
    const desired =
      this.mode === 'REFOCUS_TO_PHONE' || this.mode === 'PHONE_LOCKED'
        ? 1
        : this.mode === 'REFOCUS_TO_WORLD' || this.mode === 'WORLD_LOCKED'
          ? 0
          : target;

    this.nearFocus = approach(this.nearFocus, desired, dtMs, this.config.focusTransitionMs);

    if (this.nearFocus > 0.995 && desired === 1) this.mode = 'PHONE_LOCKED';
    if (this.nearFocus < 0.005 && desired === 0) this.mode = 'WORLD_LOCKED';

    return this.getState();
  }
}

function approach(current: number, target: number, dtMs: number, durationMs: number): number {
  if (durationMs <= 0) return target;
  const step = dtMs / durationMs;
  if (current < target) return Math.min(target, current + step);
  if (current > target) return Math.max(target, current - step);
  return current;
}

export function worldBlurRadius(
  nearFocus: number,
  eccentricity: number,
  depthBlur: number,
  peripheralBlur: number,
): number {
  const a = nearFocus * depthBlur;
  const b = (1 - nearFocus) * peripheralBlur * eccentricity;
  return Math.hypot(a, b);
}

export function nearBlurRadius(nearFocus: number, phoneBlur: number): number {
  return (1 - nearFocus) * phoneBlur;
}

export function eccentricity(distanceNorm: number, r0: number, r1: number): number {
  if (distanceNorm <= r0) return 0;
  if (distanceNorm >= r1) return 1;
  const t = (distanceNorm - r0) / Math.max(r1 - r0, 1e-6);
  return t * t * (3 - 2 * t);
}

import type { PrototypeConfig } from '../config';
import type { Pedestrian } from '../world/Pedestrian';
import { distanceToQuad, type PhoneScreenQuad } from './PhoneHitTest';

export interface PedestrianProjection {
  id: string;
  centerX: number;
  centerY: number;
  halfW: number;
  halfH: number;
  onScreen: boolean;
}

export class AnomalyController {
  private restoreUntil = new Map<string, number>();

  constructor(private config: PrototypeConfig) {}

  setConfig(config: PrototypeConfig): void {
    this.config = config;
  }

  update(args: {
    nowMs: number;
    nearFocus: number;
    gazeX: number;
    gazeY: number;
    phoneQuad: PhoneScreenQuad;
    pedestrians: Pedestrian[];
    projections: PedestrianProjection[];
  }): void {
    const { nowMs, nearFocus, gazeX, gazeY, phoneQuad, pedestrians, projections } = args;
    const phoneLocked = nearFocus > 0.7;
    const projById = new Map(projections.map((p) => [p.id, p]));

    for (const ped of pedestrians) {
      const proj = projById.get(ped.id);
      if (!proj || !proj.onScreen) {
        continue;
      }

      const dist = distanceToAabb(gazeX, gazeY, proj);
      const inClear = dist <= this.config.anomalyClearRadius;
      const inRelease = dist <= this.config.anomalyReleaseRadius;
      const inPhone = distanceToQuad({ x: proj.centerX, y: proj.centerY }, phoneQuad) === 0;

      const holdUntil = this.restoreUntil.get(ped.id) ?? 0;

      if (!phoneLocked || inClear || inPhone || nowMs < holdUntil) {
        if (ped.appearance !== 'human') {
          ped.appearance = 'human';
          ped.lastSwitchMs = nowMs;
        }
        if (inClear || inPhone) {
          this.restoreUntil.set(ped.id, nowMs + this.config.restoreHoldMs);
        }
        continue;
      }

      if (
        ped.eligibleForAnomaly &&
        ped.appearance === 'human' &&
        !inRelease &&
        nowMs - ped.lastSwitchMs > this.config.anomalyCooldownMs &&
        nowMs >= holdUntil
      ) {
        ped.appearance = 'cartoon';
        ped.lastSwitchMs = nowMs;
      }
    }
  }
}

function distanceToAabb(x: number, y: number, box: PedestrianProjection): number {
  const minX = box.centerX - box.halfW;
  const maxX = box.centerX + box.halfW;
  const minY = box.centerY - box.halfH;
  const maxY = box.centerY + box.halfH;
  const dx = x < minX ? minX - x : x > maxX ? x - maxX : 0;
  const dy = y < minY ? minY - y : y > maxY ? y - maxY : 0;
  return Math.hypot(dx, dy);
}

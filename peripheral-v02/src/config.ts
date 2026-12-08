export type QualityTier = 'low' | 'standard' | 'high';

export interface PrototypeConfig {
  eyeHeight: number;
  lookDownDeg: number;
  phoneDistance: number;
  phoneWidth: number;
  phoneHeight: number;
  phoneEnterInset: number;
  phoneExitExpand: number;
  enterConfirmMs: number;
  exitConfirmMs: number;
  focusTransitionMs: number;
  gazeTauMs: number;
  r0: number;
  r1: number;
  depthBlurPx: number;
  phoneBlurPx: number;
  peripheralBlurPx: number;
  anomalyClearRadius: number;
  anomalyReleaseRadius: number;
  anomalyCooldownMs: number;
  restoreHoldMs: number;
  phoneZoom: number;
  pedestrianCount: number;
  anomalyEligibleCount: number;
  maxDpr: number;
  worldRenderScale: number;
  blurLevels: number;
}

export const DEFAULT_CONFIG: PrototypeConfig = {
  eyeHeight: 5.4,
  lookDownDeg: 12,
  phoneDistance: 0.4,
  phoneWidth: 0.095,
  phoneHeight: 0.19,
  phoneEnterInset: 0.015,
  phoneExitExpand: 0.03,
  enterConfirmMs: 70,
  exitConfirmMs: 45,
  focusTransitionMs: 160,
  gazeTauMs: 40,
  r0: 0.15,
  r1: 0.48,
  depthBlurPx: 11,
  phoneBlurPx: 14,
  peripheralBlurPx: 7,
  anomalyClearRadius: 0.18,
  anomalyReleaseRadius: 0.3,
  anomalyCooldownMs: 900,
  restoreHoldMs: 350,
  phoneZoom: 1,
  pedestrianCount: 14,
  anomalyEligibleCount: 3,
  maxDpr: 1.5,
  worldRenderScale: 0.75,
  blurLevels: 3,
};

export function configForTier(tier: QualityTier): Partial<PrototypeConfig> {
  switch (tier) {
    case 'low':
      return { worldRenderScale: 0.5, maxDpr: 1.25, blurLevels: 2, pedestrianCount: 10 };
    case 'high':
      return { worldRenderScale: 1, maxDpr: 1.75, blurLevels: 4, pedestrianCount: 18 };
    default:
      return { worldRenderScale: 0.75, maxDpr: 1.5, blurLevels: 3, pedestrianCount: 14 };
  }
}

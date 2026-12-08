export type Vec3 = { x: number; y: number; z: number };

export type PedestrianAction = 'walk' | 'phoneWalk' | 'schoolWalk';
export type PedestrianVariant = 'human' | 'frog' | 'dog';
export type Appearance = 'human' | 'cartoon';

export interface Pedestrian {
  id: string;
  pathId: string;
  position: Vec3;
  velocity: Vec3;
  heading: number;
  animationTime: number;
  gaitPhase: number;
  action: PedestrianAction;
  variant: PedestrianVariant;
  eligibleForAnomaly: boolean;
  appearance: Appearance;
  lastSwitchMs: number;
  speed: number;
  pathT: number;
  pathDir: 1 | -1;
  color: number;
  height: number;
  /** Screen lane, 0–1 left to right. Survives world placement. */
  screenU: number;
  /** Screen lane, 0–1 top to bottom (feet). */
  screenV: number;
  /** Height as a fraction of the frame. */
  frameHeight: number;
}

export function createPedestrian(partial: Omit<Pedestrian, 'velocity' | 'gaitPhase' | 'appearance' | 'lastSwitchMs' | 'animationTime' | 'screenU' | 'screenV' | 'frameHeight'> & {
  animationTime?: number;
  screenU?: number;
  screenV?: number;
  frameHeight?: number;
}): Pedestrian {
  return {
    ...partial,
    animationTime: partial.animationTime ?? 0,
    velocity: { x: 0, y: 0, z: 0 },
    gaitPhase: 0,
    appearance: 'human',
    lastSwitchMs: 0,
    screenU: partial.screenU ?? partial.position.x,
    screenV: partial.screenV ?? partial.position.y,
    frameHeight: partial.frameHeight ?? partial.position.z,
  };
}

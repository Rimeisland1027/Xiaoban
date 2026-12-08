import type { PrototypeConfig } from '../config';
import { createPedestrian, type Pedestrian } from './Pedestrian';
import { pathLength, samplePath, STREET_PATHS } from './Paths';

const HUMAN_COLORS = [0xb08968, 0x8d6e63, 0x6d4c41, 0xc2a383, 0x9e9e9e, 0x795548];

export class Simulation {
  pedestrians: Pedestrian[] = [];
  frozen = false;
  timeMs = 0;

  constructor(private config: PrototypeConfig) {
    this.rebuildPedestrians();
  }

  setConfig(config: PrototypeConfig): void {
    const countChanged = config.pedestrianCount !== this.config.pedestrianCount;
    this.config = config;
    if (countChanged) this.rebuildPedestrians();
  }

  rebuildPedestrians(): void {
    const next: Pedestrian[] = [];
    for (let i = 0; i < this.config.pedestrianCount; i += 1) {
      const path = STREET_PATHS[i % STREET_PATHS.length]!;
      const variant = i % 5 === 0 ? 'dog' : i % 7 === 0 ? 'frog' : 'human';
      const action = variant === 'dog' ? 'schoolWalk' : i % 3 === 0 ? 'phoneWalk' : 'walk';
      const speed = 0.85 + (i % 5) * 0.12;
      const pathT = (i * 0.137) % 1;
      const sample = samplePath(path, pathT);
      next.push(
        createPedestrian({
          id: `p-${i}`,
          pathId: path.id,
          position: sample.position,
          heading: sample.heading,
          action,
          variant,
          eligibleForAnomaly: i < this.config.anomalyEligibleCount,
          speed,
          pathT,
          pathDir: i % 2 === 0 ? 1 : -1,
          color: HUMAN_COLORS[i % HUMAN_COLORS.length]!,
          height: variant === 'dog' ? 0.85 : 1.55 + (i % 4) * 0.05,
        }),
      );
    }
    this.pedestrians = next;
  }

  update(dtMs: number): void {
    this.timeMs += dtMs;
    if (this.frozen) return;
    const dt = dtMs / 1000;

    for (const ped of this.pedestrians) {
      const path = STREET_PATHS.find((p) => p.id === ped.pathId) ?? STREET_PATHS[0]!;
      const len = pathLength(path);
      ped.pathT = ((ped.pathT + (ped.speed * dt * ped.pathDir) / len) % 1 + 1) % 1;
      const before = { ...ped.position };
      const sample = samplePath(path, ped.pathT);
      ped.position = sample.position;
      ped.heading = sample.heading;
      ped.velocity = {
        x: (ped.position.x - before.x) / Math.max(dt, 1e-4),
        y: 0,
        z: (ped.position.z - before.z) / Math.max(dt, 1e-4),
      };
      ped.animationTime += dt;
      ped.gaitPhase = (ped.animationTime * ped.speed * 1.7) % 1;
    }
  }
}

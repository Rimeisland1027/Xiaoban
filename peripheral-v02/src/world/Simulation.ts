import type { PrototypeConfig } from '../config';
import { createPedestrian, type Pedestrian } from './Pedestrian';
import { pathLength, samplePath, STREET_PATHS } from './Paths';

const COAT_COLORS = [0x243044, 0xb23b3b, 0xd9d3c8, 0x3e6b4f, 0x1c1c1c, 0x8d5a3c, 0x355f86];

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
      const eligible = i < this.config.anomalyEligibleCount;
      const variant = !eligible ? 'human' : i % 2 === 0 ? 'dog' : 'frog';
      const action = variant === 'dog' ? 'schoolWalk' : i % 3 === 0 ? 'phoneWalk' : 'walk';
      const speed = 0.03 + (i % 5) * 0.006;
      const edgeSlots = [0.06, 0.9, 0.16];
      const pathT = eligible ? edgeSlots[i] ?? 0.1 : (0.2 + i * 0.07) % 1;
      const sample = samplePath(path, pathT);
      next.push(
        createPedestrian({
          id: `p-${i}`,
          pathId: path.id,
          position: sample.position,
          heading: sample.heading,
          action,
          variant,
          eligibleForAnomaly: eligible,
          speed,
          pathT,
          pathDir: i % 2 === 0 ? 1 : -1,
          color: COAT_COLORS[i % COAT_COLORS.length]!,
          height: sample.position.z,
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
      const beforeU = ped.screenU;
      const sample = samplePath(path, ped.pathT);
      ped.screenU = sample.position.x;
      ped.screenV = sample.position.y;
      ped.frameHeight = sample.position.z;
      ped.heading = sample.heading;
      ped.velocity = {
        x: (ped.screenU - beforeU) / Math.max(dt, 1e-4),
        y: 0,
        z: 0,
      };
      ped.animationTime += dt;
      ped.gaitPhase = (ped.animationTime * ped.speed * 1.7) % 1;
    }
  }
}

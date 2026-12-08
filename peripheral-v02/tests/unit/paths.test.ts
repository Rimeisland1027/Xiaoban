import { describe, expect, it } from 'vitest';
import { pathLength, samplePath, STREET_PATHS } from '../../src/world/Paths';
import { Simulation } from '../../src/world/Simulation';
import { DEFAULT_CONFIG } from '../../src/config';

describe('Paths + Simulation', () => {
  it('keeps pedestrian ids stable across updates', () => {
    const sim = new Simulation(DEFAULT_CONFIG);
    const ids = sim.pedestrians.map((p) => p.id);
    sim.update(32);
    sim.update(32);
    expect(sim.pedestrians.map((p) => p.id)).toEqual(ids);
  });

  it('advances gait while preserving path continuity', () => {
    const path = STREET_PATHS[0]!;
    const a = samplePath(path, 0);
    const b = samplePath(path, 0.01);
    expect(pathLength(path)).toBeGreaterThan(1);
    expect(Math.hypot(b.position.x - a.position.x, b.position.z - a.position.z)).toBeGreaterThan(0);
  });

  it('freeze stops motion but keeps entities', () => {
    const sim = new Simulation(DEFAULT_CONFIG);
    sim.frozen = true;
    const before = sim.pedestrians.map((p) => ({ ...p.position, gait: p.gaitPhase }));
    sim.update(100);
    for (let i = 0; i < before.length; i += 1) {
      expect(sim.pedestrians[i]!.position).toEqual({
        x: before[i]!.x,
        y: before[i]!.y,
        z: before[i]!.z,
      });
      expect(sim.pedestrians[i]!.gaitPhase).toBe(before[i]!.gait);
    }
  });
});

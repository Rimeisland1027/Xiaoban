import type { Vec3 } from './Pedestrian';

export interface PathDef {
  id: string;
  points: Vec3[];
  loop: boolean;
}

export const STREET_PATHS: PathDef[] = [
  {
    id: 'sidewalk-near',
    loop: true,
    points: [
      { x: -14, y: 0, z: 6.5 },
      { x: 14, y: 0, z: 6.7 },
    ],
  },
  {
    id: 'sidewalk-far',
    loop: true,
    points: [
      { x: 13, y: 0, z: 14.5 },
      { x: -13, y: 0, z: 14.2 },
    ],
  },
  {
    id: 'cross-mid',
    loop: true,
    points: [
      { x: -10, y: 0, z: 10.0 },
      { x: -2, y: 0, z: 10.6 },
      { x: 6, y: 0, z: 10.2 },
      { x: 12, y: 0, z: 11.0 },
      { x: 6, y: 0, z: 11.4 },
      { x: -2, y: 0, z: 11.0 },
    ],
  },
];

export function samplePath(path: PathDef, t: number): { position: Vec3; heading: number } {
  const pts = path.points;
  if (pts.length === 1) {
    return { position: { ...pts[0]! }, heading: 0 };
  }

  const segCount = path.loop ? pts.length : pts.length - 1;
  const wrapped = ((t % 1) + 1) % 1;
  const scaled = wrapped * segCount;
  const i = Math.floor(scaled) % pts.length;
  const next = path.loop ? (i + 1) % pts.length : Math.min(i + 1, pts.length - 1);
  const localT = scaled - Math.floor(scaled);
  const a = pts[i]!;
  const b = pts[next]!;
  const position = {
    x: a.x + (b.x - a.x) * localT,
    y: a.y + (b.y - a.y) * localT,
    z: a.z + (b.z - a.z) * localT,
  };
  const heading = Math.atan2(b.x - a.x, b.z - a.z);
  return { position, heading };
}

export function pathLength(path: PathDef): number {
  let len = 0;
  for (let i = 0; i < path.points.length - 1; i += 1) {
    const a = path.points[i]!;
    const b = path.points[i + 1]!;
    len += Math.hypot(b.x - a.x, b.z - a.z);
  }
  if (path.loop && path.points.length > 1) {
    const a = path.points[path.points.length - 1]!;
    const b = path.points[0]!;
    len += Math.hypot(b.x - a.x, b.z - a.z);
  }
  return Math.max(len, 1e-3);
}

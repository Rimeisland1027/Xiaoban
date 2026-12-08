import type { Vec3 } from './Pedestrian';

export interface PathDef {
  id: string;
  points: Vec3[];
  loop: boolean;
}

/**
 * Screen-space lanes on the street photo.
 * x: 0 left → 1 right, y: 0 top → 1 bottom (feet), z: height as a fraction of the frame.
 */
export const STREET_PATHS: PathDef[] = [
  {
    id: 'shop-sidewalk',
    loop: true,
    points: [
      { x: -0.04, y: 0.545, z: 0.085 },
      { x: 1.04, y: 0.545, z: 0.085 },
    ],
  },
  {
    id: 'curb',
    loop: true,
    points: [
      { x: 1.04, y: 0.62, z: 0.1 },
      { x: -0.04, y: 0.62, z: 0.1 },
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

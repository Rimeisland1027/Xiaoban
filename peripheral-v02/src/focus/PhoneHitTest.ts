export type Point2 = { x: number; y: number };

/** Axis-aligned phone quad in normalized top-left UV space. */
export interface PhoneScreenQuad {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export function expandQuad(quad: PhoneScreenQuad, amount: number): PhoneScreenQuad {
  return {
    left: quad.left - amount,
    top: quad.top - amount,
    right: quad.right + amount,
    bottom: quad.bottom + amount,
  };
}

export function insetQuad(quad: PhoneScreenQuad, amount: number): PhoneScreenQuad {
  return expandQuad(quad, -amount);
}

export function pointInQuad(point: Point2, quad: PhoneScreenQuad): boolean {
  return (
    point.x >= quad.left &&
    point.x <= quad.right &&
    point.y >= quad.top &&
    point.y <= quad.bottom
  );
}

export function distanceToQuad(point: Point2, quad: PhoneScreenQuad): number {
  const dx = point.x < quad.left ? quad.left - point.x : point.x > quad.right ? point.x - quad.right : 0;
  const dy = point.y < quad.top ? quad.top - point.y : point.y > quad.bottom ? point.y - quad.bottom : 0;
  return Math.hypot(dx, dy);
}

import { describe, expect, it } from 'vitest';
import {
  eccentricity,
  FocusController,
  nearBlurRadius,
  worldBlurRadius,
} from '../../src/focus/FocusController';
import { expandQuad, insetQuad, pointInQuad } from '../../src/focus/PhoneHitTest';
import { GazeFilter } from '../../src/focus/GazeFilter';
import { sampleReplay, DEFAULT_REPLAY } from '../../src/input/ReplayGaze';
import { DEFAULT_CONFIG } from '../../src/config';

describe('PhoneHitTest', () => {
  const quad = { left: 0.4, top: 0.2, right: 0.6, bottom: 0.8 };

  it('detects points inside the phone quad', () => {
    expect(pointInQuad({ x: 0.5, y: 0.5 }, quad)).toBe(true);
    expect(pointInQuad({ x: 0.1, y: 0.5 }, quad)).toBe(false);
  });

  it('applies enter/exit hysteresis pads', () => {
    const enter = insetQuad(quad, 0.02);
    const exit = expandQuad(quad, 0.03);
    expect(enter.left).toBeGreaterThan(quad.left);
    expect(exit.left).toBeLessThan(quad.left);
  });
});

describe('FocusController', () => {
  it('keeps nearFocus at 1 while gaze stays on phone', () => {
    const focus = new FocusController(DEFAULT_CONFIG);
    const phone = { left: 0.35, top: 0.25, right: 0.65, bottom: 0.85 };
    let state = focus.getState();
    for (let t = 0; t < 500; t += 16) {
      state = focus.update(
        t,
        { x: 0.5, y: 0.5, timestampMs: t, confidence: 1, valid: true, source: 'pointer' },
        phone,
        16,
      );
    }
    expect(state.nearFocus).toBeGreaterThan(0.95);
    expect(nearBlurRadius(state.nearFocus, 14)).toBeLessThan(1);
  });

  it('transitions toward world focus when gaze leaves phone', () => {
    const focus = new FocusController(DEFAULT_CONFIG);
    const phone = { left: 0.35, top: 0.25, right: 0.65, bottom: 0.85 };
    let state = focus.getState();
    for (let t = 0; t < 300; t += 16) {
      state = focus.update(
        t,
        { x: 0.5, y: 0.5, timestampMs: t, confidence: 1, valid: true, source: 'pointer' },
        phone,
        16,
      );
    }
    for (let t = 300; t < 900; t += 16) {
      state = focus.update(
        t,
        { x: 0.15, y: 0.25, timestampMs: t, confidence: 1, valid: true, source: 'pointer' },
        phone,
        16,
      );
    }
    expect(state.nearFocus).toBeLessThan(0.2);
    expect(state.mode === 'WORLD_LOCKED' || state.mode === 'REFOCUS_TO_WORLD').toBe(true);
  });
});

describe('blur field helpers', () => {
  it('phone lock yields only depth blur on world', () => {
    expect(worldBlurRadius(1, 1, 12, 8)).toBeCloseTo(12, 5);
    expect(nearBlurRadius(1, 14)).toBe(0);
  });

  it('world lock clears center and grows outward', () => {
    expect(worldBlurRadius(0, 0, 12, 8)).toBeCloseTo(0, 5);
    expect(worldBlurRadius(0, 1, 12, 8)).toBeCloseTo(8, 5);
    expect(eccentricity(0.1, 0.15, 0.48)).toBe(0);
    expect(eccentricity(0.48, 0.15, 0.48)).toBe(1);
  });
});

describe('GazeFilter + replay', () => {
  it('smooths raw gaze without hard snap', () => {
    const filter = new GazeFilter(40);
    filter.push({ x: 0.1, y: 0.1, timestampMs: 0, confidence: 1, valid: true, source: 'pointer' });
    const next = filter.push({
      x: 0.9,
      y: 0.9,
      timestampMs: 16,
      confidence: 1,
      valid: true,
      source: 'pointer',
    });
    expect(next.filtered).not.toBeNull();
    expect(next.filtered!.x).toBeGreaterThan(0.1);
    expect(next.filtered!.x).toBeLessThan(0.9);
  });

  it('samples deterministic replay keys', () => {
    const a = sampleReplay(DEFAULT_REPLAY, 0);
    const b = sampleReplay(DEFAULT_REPLAY, 8200);
    expect(a.x).toBeCloseTo(0.5, 5);
    expect(b.x).toBeCloseTo(0.5, 5);
  });
});

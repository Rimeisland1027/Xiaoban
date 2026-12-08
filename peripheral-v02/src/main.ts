import * as THREE from 'three';
import { configForTier, DEFAULT_CONFIG, type PrototypeConfig } from './config';
import { AnomalyController } from './focus/AnomalyController';
import { FocusController } from './focus/FocusController';
import { GazeFilter } from './focus/GazeFilter';
import type { GazeProvider } from './input/GazeProvider';
import { PointerGaze } from './input/PointerGaze';
import { ReplayGaze } from './input/ReplayGaze';
import { RenderPipeline } from './render/RenderPipeline';
import { Controls } from './ui/Controls';
import {
  buildStreet,
  ensurePedestrianMeshes,
  fitStreetPlate,
  knockOutBlack,
  placeActors,
  syncPedestrianMeshes,
} from './world/Street';
import { Simulation } from './world/Simulation';

async function boot(): Promise<void> {
  const canvas = document.querySelector<HTMLCanvasElement>('#scene');
  const panel = document.querySelector<HTMLElement>('#debug-panel');
  if (!canvas || !panel) throw new Error('Missing #scene or #debug-panel');

  let config: PrototypeConfig = { ...DEFAULT_CONFIG };
  const controls = new Controls(panel);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: false,
    alpha: false,
    powerPreference: 'high-performance',
  });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.setClearColor(0x0d1114, 1);

  const loader = new THREE.TextureLoader();
  const street = await buildStreet(loader);
  const dogTeal = knockOutBlack(await loader.loadAsync('/assets/textures/dog-teal.webp'));
  const dogYellow = knockOutBlack(await loader.loadAsync('/assets/textures/dog-yellow.webp'));

  const simulation = new Simulation(config);
  ensurePedestrianMeshes(street, simulation.pedestrians, { dogTeal, dogYellow });

  const pipeline = new RenderPipeline(renderer, config);
  const gazeFilter = new GazeFilter(config.gazeTauMs);
  const focusController = new FocusController(config);
  const anomalyController = new AnomalyController(config);

  const pointerGaze = new PointerGaze(canvas);
  const replayGaze = new ReplayGaze();
  const gazeQuery = new URLSearchParams(location.search).get('gaze');
  const forcedGaze = gazeQuery?.split(',').map(Number);
  const staticGaze: GazeProvider | null =
    forcedGaze && forcedGaze.length === 2 && forcedGaze.every((n) => Number.isFinite(n))
      ? {
          id: 'replay',
          async start() {},
          async stop() {},
          read: () => ({
            x: Math.min(1, Math.max(0, forcedGaze[0]!)),
            y: Math.min(1, Math.max(0, forcedGaze[1]!)),
            timestampMs: performance.now(),
            confidence: 1,
            valid: true,
            source: 'replay',
          }),
        }
      : null;
  let activeGaze: GazeProvider = staticGaze ?? pointerGaze;
  await activeGaze.start();

  const resize = (): void => {
    const rect = canvas.getBoundingClientRect();
    pipeline.resize(rect.width, rect.height);
  };
  resize();
  window.addEventListener('resize', resize);

  controls.onChange(async (values) => {
    config = {
      ...config,
      ...configForTier(values.qualityTier),
      phoneBlurPx: values.phoneBlur,
      depthBlurPx: values.depthBlur,
      peripheralBlurPx: values.peripheralBlur,
      r0: values.r0,
      r1: Math.max(values.r1, values.r0 + 0.05),
      phoneZoom: values.phoneZoom,
    };
    simulation.setConfig(config);
    ensurePedestrianMeshes(street, simulation.pedestrians, { dogTeal, dogYellow });
    pipeline.setConfig(config);
    pipeline.setShowDebug(values.showDebug);
    focusController.setConfig(config);
    anomalyController.setConfig(config);
    gazeFilter.setTau(config.gazeTauMs);
    simulation.frozen = values.freezeWorld;
    resize();

    const next: GazeProvider = staticGaze ?? (values.gazeSource === 'replay' ? replayGaze : pointerGaze);
    if (next !== activeGaze) {
      await activeGaze.stop();
      activeGaze = next;
      await activeGaze.start();
      gazeFilter.reset();
    }
  });

  let lastTs = performance.now();
  let fpsEma = 60;
  let running = true;

  const onVisibility = (): void => {
    running = document.visibilityState === 'visible';
    if (running) lastTs = performance.now();
  };
  document.addEventListener('visibilitychange', onVisibility);

  const frame = (now: number): void => {
    requestAnimationFrame(frame);
    if (!running) return;

    const dt = Math.min(50, now - lastTs);
    lastTs = now;

    const raw = activeGaze.read();
    const { filtered } = gazeFilter.push(raw);

    simulation.update(dt);
    fitStreetPlate(street.backdrop, pipeline.eyeCamera);
    placeActors(simulation.pedestrians, pipeline.eyeCamera);
    const phoneQuad = pipeline.getPhoneQuad();
    const focus = focusController.update(now, filtered, phoneQuad, dt);

    const projections = simulation.pedestrians.map((ped) => {
      const head = new THREE.Vector3(ped.position.x, ped.position.y + ped.height * 0.72, ped.position.z);
      const projected = pipeline.projectWorldPoint(head);
      return {
        id: ped.id,
        centerX: projected.x,
        centerY: projected.y,
        halfW: 0.03,
        halfH: 0.06,
        onScreen: projected.onScreen,
      };
    });

    anomalyController.update({
      nowMs: now,
      nearFocus: focus.nearFocus,
      gazeX: focus.gazeX,
      gazeY: focus.gazeY,
      phoneQuad,
      pedestrians: simulation.pedestrians,
      projections,
    });

    const metrics = pipeline.render(
      street.worldScene,
      focus,
      () => syncPedestrianMeshes(street, simulation.pedestrians, 'normal', pipeline.eyeCamera),
      () => syncPedestrianMeshes(street, simulation.pedestrians, 'perceptual', pipeline.eyeCamera),
    );

    const fps = 1000 / Math.max(metrics.frameMs, 0.001);
    fpsEma = fpsEma * 0.9 + fps * 0.1;
    const cartoonCount = simulation.pedestrians.filter((p) => p.appearance === 'cartoon').length;
    controls.setMetrics(
      [
        `mode          ${focus.mode}`,
        `nearFocus     ${focus.nearFocus.toFixed(3)}`,
        `gaze          ${focus.gazeX.toFixed(3)}, ${focus.gazeY.toFixed(3)}`,
        `source        ${filtered?.source ?? 'none'}`,
        `fps ~         ${fpsEma.toFixed(1)}`,
        `frame ms      ${metrics.frameMs.toFixed(2)}`,
        `rt            ${metrics.rtWidth}×${metrics.rtHeight}`,
        `cartoon now   ${cartoonCount}`,
        `phone quad    ${fmtQuad(phoneQuad)}`,
      ].join('\n'),
    );
  };

  requestAnimationFrame(frame);

  window.addEventListener('beforeunload', () => {
    void activeGaze.stop();
    pipeline.dispose();
    street.dispose();
    dogTeal.dispose();
    dogYellow.dispose();
  });
}

function fmtQuad(q: { left: number; right: number; top: number; bottom: number }): string {
  return `${q.left.toFixed(2)}:${q.right.toFixed(2)} / ${q.top.toFixed(2)}:${q.bottom.toFixed(2)}`;
}

boot().catch((err) => {
  console.error(err);
  document.body.innerHTML = `<pre style="color:#f88;padding:24px;font:14px/1.4 monospace">Failed to start prototype:\n${String(err)}</pre>`;
});

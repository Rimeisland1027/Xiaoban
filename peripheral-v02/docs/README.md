# peripheral-v02

P0 dual-focus prototype from《原型开发指南 v0.2》.

Audience stands at a second-floor window holding a phone. Gaze on the phone locks a sharp near plane; gaze on the street unlocks a moving far clear spot. Cartoon substitutes only appear outside the clear spot while the phone stays locked. No camera eye-tracking, photos, scores, or story goals in this build.

## Run

```bash
cd peripheral-v02
npm ci
npm run dev
npm run build
npm run test
```

Open the Vite URL (desktop Chrome/Edge first). Move the pointer to steer gaze, or switch **Gaze source → Auto replay path**.

## Layout

- `src/input` — gaze providers (pointer / replay)
- `src/focus` — filter, phone hit test, focus + anomaly controllers
- `src/world` — shared street simulation and pedestrians
- `src/render` — dual RT pipeline, blur pyramid, phone window crop, composite
- `public/assets/textures` — street plate + dog walk sprites

## Known limits (P0)

- Street uses a photo plate + simple ground geometry, not full building meshes.
- Cartoon dogs are sprite sheets; frogs are low-poly stand-ins.
- Eye-tracking (WebGazer / MediaPipe) is intentionally not wired yet.
- iOS Safari and real camera metrics are deferred to P1 device logs.

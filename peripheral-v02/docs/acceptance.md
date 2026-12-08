# Acceptance notes (P0)

Manual checks against guide A01–A12 / A15 (camera items deferred).

| ID | Result in this prototype | How to verify |
| --- | --- | --- |
| A01 | Implemented | Move gaze across phone center/corners; `nearFocus≈1` keeps phone blur 0 |
| A02 | Implemented | Jump gaze from phone to right sidewalk; clear spot follows, phone softens |
| A03 | Implemented | Diagonal sweep; clear region is radial, not L/C/R blocks |
| A04 | Implemented | Return gaze to any phone corner; whole phone resharpens together |
| A05 | Implemented | Hover phone border; enter/exit hysteresis reduces flip-flop |
| A06 | Partial | Window crop shares the normal RT; aspect matched to phone quad |
| A07 | Implemented | Pedestrian IDs/paths persist; anomaly swaps appearance only |
| A08 | Implemented | Phone samples NormalWorldRT; anomalies only on perceptual far pass |
| A09 | Implemented | Separable Gaussian pyramid, not opacity tricks |
| A10 | Partial | Responsive canvas + DPR cap; needs real iOS Safari pass |
| A11 | Partial | Quality tier scales RT; record FPS in debug panel |
| A12 | N/A (P1) | No camera stream yet; pointer/replay remain available |
| A15 | Implemented | No capture/task/score/story systems |

Automated coverage: `npm run test` (focus math, hysteresis, replay, pedestrian continuity).

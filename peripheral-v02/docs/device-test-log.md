# Device test log

| When (Asia/Tokyo) | Device | Browser | Mode | Notes |
| --- | --- | --- | --- | --- |
| 2026-12-08 12:42 JST | Cloud agent VM (software WebGL / SwiftShader) | Chromium | pointer + replay | Street facades visible; PHONE_LOCKED / WORLD_LOCKED transitions OK; phone window crop shows street; cartoon sprites present but soft under depth blur; measured RAF ~6fps on SwiftShader (panel submit-time FPS not meaningful) |
| pending | iPhone Safari | Safari | pointer | P0 touch check |
| pending | Android Chrome | Chrome | pointer | P0 touch check |

P1 camera columns (sample rate, calibration error, permission deny) intentionally blank until eye-tracking lands.

Artifacts from agent verification:
- `/opt/cursor/artifacts/peripheral-v02-phone-locked.png`
- `/opt/cursor/artifacts/peripheral-v02-world-locked.png`
- `/opt/cursor/artifacts/peripheral-v02-gaze-demo.mp4`

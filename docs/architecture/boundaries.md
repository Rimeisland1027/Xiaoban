# Architecture boundaries: upstream base vs. our work

This note exists so that the boundary can be stated in one sentence during a
review without improvising. Sizes were measured on the operator machine on
2026-12-12/13; they include tests and comments and are only indicative.

## One sentence

The device side sits on two MIT-licensed upstream projects. **The tutoring
layer is ours**: what is taught, how it is graded, how long we wait for a child
to finish a sentence, where the result is recorded, and what to practise next.

## Layers

| Layer | Source | Size | Where in this repo |
| --- | --- | --- | --- |
| ESP32 firmware framework, audio pipeline, protocol, LVGL, board drivers | xiaozhi-esp32 (MIT) | upstream `main/` ~26k lines + 23 managed components | Not vendored; only board code and diffs |
| Voice service: VAD / ASR / TTS, sessions, LLM chat | xiaozhi-esp32-server (MIT) | ~33k lines | Not vendored; only `voice/` modules and `patches/` |
| ASR / VAD / TTS models | Silero, SenseVoice, CosyVoice3 | — | Weights not included |
| **Grading and question service (8092)** | **ours** | **~16k lines of Python** | `server/` |
| **Knowledge graph, review scheduling, gateway (8096 / 8088)** | **ours** | in `server/knowledge_*.py`, `server/local_gateway.py` | `server/` |
| **Parent pages, single-question page, star map, knowledge tree** | **ours** | **~6.3k lines** | `web/xiaoban/` |
| **Board-level UI** | **ours** | **~3.8k lines of C++** | `firmware/xiaozhi_tutor/boards/` |
| **Question bank** | **ours** (written against PEP textbooks) | **1,385 questions**, 337 knowledge points | `knowledge_base/` |
| **Tutoring dialogue flow** | **ours** | ~900 lines | `voice/` |
| **Per-question listening policy and semantic completeness** | **ours** | ~500 lines of diffs (overlapping) | `server/listen_policy.py`, `voice/completeness.py`, `patches/` |
| Tooling | ours | ~2.7k lines | `tools/` |

## Voice service changes

Files changed in, or added to, the upstream runtime directory:

| Upstream path | Our file | What it does |
| --- | --- | --- |
| `core/providers/vad/silero.py` | patch only | per-question silence thresholds, first-speech and maximum-answer timers, pause probe |
| `core/providers/asr/base.py` | patch only | probe recognition, multi-segment merging, turn record |
| `core/providers/asr/completeness.py` | `voice/completeness.py` | local completeness rules (points, character count, continuation cues, submit commands) |
| `core/connection.py` | patch only | per-turn state reset |
| `core/handle/tutorFlow.py` | `voice/tutorFlow.py` | tutoring flow: confirm, ask, grade, follow-up, next question, review commands |
| `core/handle/knowledgeVoice.py` | `voice/knowledgeVoice.py` | device-credential bridge to the 8096 knowledge service |
| `core/handle/sleepHandle.py` | `voice/sleepHandle.py` | no sleep during a review |
| `core/handle/reviewAudio.py` | `voice/reviewAudio.py` | pre-generated invitation audio |
| `core/providers/tts/cosyvoice3_local.py` | `voice/cosyvoice3_local.py` | local TTS integration |

To restore: deploy the upstream server, apply `patches/*.patch`, and copy the
files from `voice/` to the paths above (the patches cover the files that also
exist upstream; the `voice/` files are our own modules).

## Firmware changes

- `firmware/xiaozhi_tutor/boards/`: round-screen scene, reader paging, cards,
  bold text, touch, Wi-Fi setup, review status hints.
- `firmware/xiaozhi_tutor/main/`: application and protocol changes
  (`application.h`, `protocols/websocket_protocol.cc`, etc.).
- `firmware/wake_word/`: wake-word detector sources; the wake word "小伴" is
  registered in the board configuration, the upstream default wake word is kept
  for compatibility.
- To restore: use the upstream ESP-IDF 5.4.1 project, copy the board directory
  into `main/boards/`, copy the `main/` files to their upstream locations, and
  build with `idf.py build`.

## How to describe it outside

> The device side of Xiaoban is built on an open-source ESP32 voice base (MIT).
> On top of it we designed the whole tutoring layer: the question bank and
> grading, per-question listening with semantic completeness, the tutoring
> dialogue, the knowledge graph and review scheduling, and the round-screen
> interaction. The base listens and speaks; the tutoring brain and the learning
> loop are ours.

## Licenses

- xiaozhi-esp32: MIT, Copyright (c) 2024 Xiaoxia.
- xiaozhi-esp32-server: MIT, Copyright (c) 2025 xinnan-tech.
- The rest of this repository: Apache-2.0.
- Question banks are written against the PEP textbooks for this project's
  teaching and demonstration only; textbook text, PDFs, model weights and
  student data are not distributed with the repository.

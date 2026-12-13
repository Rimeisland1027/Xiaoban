[![tests](https://github.com/Rimeisland1027/Xiaoban/actions/workflows/tests.yml/badge.svg)](https://github.com/Rimeisland1027/Xiaoban/actions/workflows/tests.yml)

# Xiaoban — a patient voice tutor for primary-school kids

Xiaoban is a round-screen ESP32-S3 companion robot for primary-school children. A parent picks a lesson on the web page; the child wakes the robot and says “start review”. Xiaoban asks the questions, listens according to the type of question, grades the spoken answer, asks at most one follow-up when something is missing, and writes the result into a personal knowledge graph that drives the next review.

This is a **private repository** for project source, question banks, documentation and development logs. Textbook PDFs, firmware images, model weights and student records are not stored here.

## How it works

```
┌────────────────────┐        WebSocket / OTA        ┌──────────────────────────┐
│ ESP32-S3 round LCD │ ◀───────────────────────────▶ │ voice service (upstream  │
│ firmware           │   audio, JSON control frames  │ xiaozhi-esp32-server +   │
│ (upstream          │                               │ our tutor modules)       │
│ xiaozhi-esp32 +    │                               │  · per-question policy   │
│ our board UI)      │                               │  · semantic completeness │
└────────────────────┘                               └────────────┬─────────────┘
                                                                  │ HTTP
                                                     ┌────────────▼─────────────┐
                                                     │ 8092 grading service     │
                                                     │  · question bank         │
                                                     │  · grading rules         │
                                                     │  · cards, single-question│
                                                     │    debug, review state   │
                                                     └────────────┬─────────────┘
                                                                  │
                          ┌───────────────────────────────────────┼──────────────────┐
                          │                                       │                  │
                ┌─────────▼─────────┐                  ┌──────────▼────────┐  ┌──────▼──────┐
                │ 8096 knowledge    │                  │ 8088 gateway +    │  │ 8095 TTS    │
                │ graph / FSRS      │                  │ parent pages      │  │ (CosyVoice) │
                └───────────────────┘                  └───────────────────┘  └─────────────┘
```

## Repository layout

| Path | Contents |
| --- | --- |
| `server/` | Grading and question service (8092), knowledge graph and review scheduling (8096), gateway (8088), regression tests |
| `voice/` | Tutor modules copied into the upstream voice server: review flow, knowledge bridge, semantic completeness, sleep handling |
| `patches/` | Diffs against the upstream voice server and firmware |
| `firmware/xiaozhi_tutor/` | Board-level sources for the upstream xiaozhi-esp32 project (round screen, reader paging, cards, touch, Wi-Fi setup) |
| `firmware/wake_word/` | Wake-word detector sources and partition map |
| `web/xiaoban/` | Parent pages: lesson selection, single-question practice, knowledge graph, knowledge tree |
| `knowledge_base/` | Question banks: 844 grade-3 questions and 541 grade-6 questions (1,385 in total), plus the legacy generators that produced the unit-1 banks |
| `tools/` | Audio generation, VAD/ASR replay, wake-model inspection |
| `deploy/` | systemd units and nginx snippets |
| `legacy/` | Superseded prototypes and old service entry points, kept for reference only |
| `docs/` | Design notes, question authoring rules, knowledge points and the development log |
| `docs/devlog/` | One entry per day plus per-topic hand-offs (content in Chinese) |

## Quick start

The grading service is plain Python and is the easiest part to run.

```bash
python -m pip install -r requirements.txt

export XIAOBAN_KB="$PWD/knowledge_base/yuwen_g3s_unit1.json"
export XIAOBAN_ENGLISH_KB="$PWD/knowledge_base/yingyu_pep_g3s_unit1.json"
export XIAOBAN_MATH_KB="$PWD/knowledge_base/shuxue_rj_g3s_unit1.json"
export XIAOBAN_YUWEN_FULL_KB="$PWD/knowledge_base/yuwen_g3s_full.json"
export XIAOBAN_PINYIN="$PWD/server/pinyin_map.json"
export XIAOBAN_DB="$PWD/tmp/xiaoban.db"
export XIAOBAN_CARDS="$PWD/tmp/cards"

python -B server/xiaoban_service.py
```

The full variable list is in [`server/env-8092.example.sh`](server/env-8092.example.sh). The web pages are served by the gateway (`server/local_gateway.py`).

### Tests

```bash
python -B -m unittest discover -s server -v
```

Two tests that read generated audio caches (`invite_audio/`, `reading_hints/`)
skip when those caches are absent; the caches are not committed. Continuous
integration runs the same suite on every push — see
[`.github/workflows/tests.yml`](.github/workflows/tests.yml).

Tools that replay real Silero VAD or SenseVoice audio need the extra packages in `requirements-tools.txt`.

### Voice service and firmware

Both are built on top of upstream projects and are not vendored here:

- **Voice service**: deploy [xiaozhi-esp32-server](https://github.com/xinnan-tech/xiaozhi-esp32-server), then apply `patches/` and copy `voice/*.py` into its `core/handle/` and `core/providers/` as described in [`docs/architecture/boundaries.md`](docs/architecture/boundaries.md).
- **Firmware**: use [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32) with ESP-IDF 5.4.1, copy `firmware/xiaozhi_tutor/` into `main/boards/`, and apply the board-level changes listed in the same document.

## Local runtime

On the operator machine the six services run from `E:/xiaoban-dev` (voice, OTA,
gateway, grading, knowledge, TTS); `AGENTS.md` lists the sync commands. Textbook
PDFs and official competition documents stay in `docs/textbooks/` and
`docs/competition/` and are not tracked.

## Design notes

- [`docs/architecture/boundaries.md`](docs/architecture/boundaries.md) — which layers come from upstream and which are ours.
- [`docs/design/question-design-spec.md`](docs/design/question-design-spec.md) — question rules: one cognitive action per item, screen text vs spoken text, evidence types (content in Chinese).
- [`docs/design/voice-spec.md`](docs/design/voice-spec.md) — voice generation rules.
- [`docs/knowledge/`](docs/knowledge/) — knowledge-point breakdown per subject.
- [`docs/questions/yuwen-g3s/`](docs/questions/yuwen-g3s/) — question-by-question review of the grade-3 Chinese bank.

The core listening logic lives in `server/listen_policy.py` (per-question policy) and `voice/completeness.py` (local semantic completeness rules).

## Data and privacy

- The question banks are written against the PEP textbooks and are used for teaching and demonstration only. Textbook text and PDFs are not redistributed here.
- Student answers and mastery records live in a local database and are never committed.
- ASR/VAD/TTS model weights are not committed.
- Debug tokens, device IDs and server credentials are placeholders or environment variables; real values stay on the operator machine.

## Documentation and history

- `docs/devlog/` keeps the day-by-day development record and per-topic hand-offs. Content is Chinese; paths are English.
- `AGENTS.md` describes the working rules for contributors and AI agents.
- Current project status (what works, what still needs a device test) is maintained in Notion; the repo mirrors the same decisions in `docs/devlog/`.

## License

Apache-2.0 for this repository (see [`LICENSE`](LICENSE)). Parts derived from upstream MIT projects remain under their original licenses — see [`NOTICE`](NOTICE).

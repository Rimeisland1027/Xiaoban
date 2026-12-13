# Repository map (operator working copy → this repository)

The operator machine keeps the active working copy (with runtime directories,
firmware images, audio caches and student databases). This repository is the
clean mirror. Use this table when syncing a change.

| Working copy | Repository | Notes |
| --- | --- | --- |
| `server/*.py`, `server/pinyin_map.json` | `server/` | grading, knowledge, gateway, tests |
| `server/*.patch` | `patches/` | diffs against the upstream voice server |
| `server/*.service`, `server/*.conf` | `deploy/` | systemd units and nginx snippets |
| `server/*.sql` | `server/` | database schema versions (read by `knowledge_store.py` from its own directory) |
| `server/bi_service*.py`, `server/setup_*.sh`, `server/asr_setup.sh`, `server/fetch_model_hf.sh` | `legacy/` | superseded prototypes and installers |
| `server/tutorFlow.py` (old, 2026-11-26) | `legacy/tutorFlow-20261126.py` | superseded by `voice/tutorFlow.py` |
| `server/plugins/tutor.py` | `legacy/tutor-plugin.py` | duplicate of the voice-side module |
| `knowledge_base/*.json`, figures | `knowledge_base/` | question banks and figure assets |
| `knowledge_base/build_unit1*.py`, `import_to_tutor.py` | `knowledge_base/` | legacy bank builders; kept next to the banks because they resolve paths relative to themselves |
| `drafts/yuwen_g3s/question_bank.json`, `voice_copy_overrides.json` | `knowledge_base/source/yuwen_g3s/` | source data used by the full-bank audit test |
| `web/xiaoban/` | `web/xiaoban/` | parent and debug pages |
| `tools/` | `tools/` | offline tooling |
| `tutor/*.py` | `legacy/tutor-engine/` | prototype review engine |
| `firmware/xiaozhi_tutor/boards/`, `main/` | same paths | board-level sources |
| `firmware/xiaozhi_tutor/server/*.py` | `voice/` | tutor modules copied into the upstream voice server |
| `firmware/xiaozhi_wake_xiaoban/` | `firmware/wake_word/` | wake-word sources |
| `docs/*.md` | `docs/design/`, `docs/knowledge/`, `docs/questions/`, `docs/hardware/` | renamed to English paths |
| `handoff/小伴日志-YYYYMMDD.md` | `docs/devlog/YYYY-MM-DD-log.md` | daily log |
| `handoff/<topic>/README.md`, `RESULT.md` | `docs/devlog/<topic>/` | per-topic hand-off |
| `handoff/notion-挑战杯-20261128/` | `docs/devlog/notion-snapshots-20261128/` | Notion snapshots |
| `UI设计规程.md` | `docs/design/ui-guidelines.md` | UI guidelines |
| `xiaoban_knowledge_graph_implementation_guide_v1.0.md` | `docs/design/knowledge-graph-guide.md` | knowledge graph guide |

## Rules

- Never copy `work/`, `tmp/`, `build/`, `logs/`, `data/`, Chrome profiles,
  `node_modules/`, `*.bin`, `*.db`, `*.pdf`, `*.wav`.
- `docs/devlog/` keeps the original Chinese text; only paths are translated.
- Repository documents (`README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`,
  `NOTICE`, `docs/README.md`, `docs/architecture/*`) are maintained in English.
- After a sync, run `python -B -m unittest discover -s server -v` from the
  repository root with the environment variables from
  `.github/workflows/tests.yml`.

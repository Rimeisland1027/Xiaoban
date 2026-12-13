# Repository map: local working copy ↔ GitHub mirror

Since 2026-12-13 the working copy on the operator machine uses the **same
layout** as the private repository. The only differences are the untracked
runtime directories, caches and third-party documents listed below.

## Tracked paths (identical in both)

```
AGENTS.md  README.md  README.zh-CN.md  CHANGELOG.md  CONTRIBUTING.md  NOTICE
LICENSE  .gitignore  .gitattributes  requirements.txt  requirements-tools.txt
server/     grading, knowledge, gateway, tests, schema SQL, fsrs_vendor
voice/      tutor modules copied into the upstream voice server
patches/    diffs against the upstream voice server and firmware
deploy/     systemd units, nginx snippets, CI definition
legacy/     superseded prototypes and old entry points
firmware/   xiaozhi_tutor/boards, xiaozhi_tutor/main, wake_word
web/xiaoban/
knowledge_base/   question banks, figures, source/yuwen_g3s, legacy builders
tools/
docs/       README, architecture/, design/, knowledge/, questions/, hardware/, devlog/
```

## Local only (never committed)

| Path | Why |
| --- | --- |
| `work/`, `tmp/`, `build/`, `data/`, `workspace/` | scratch, build output, runtime data |
| `.claude/`, `.infinite-canvas/` | tool state |
| `docs/textbooks/`, `docs/competition/` | third-party textbooks and official competition documents |
| `voice/invite_audio/`, `voice/reading_hints/`, `voice/poem_audio/` | generated audio caches (tests skip when absent) |
| `*.bin`, `*.db`, `*.wav`, `*.pdf`, images in devlog evidence | binaries and evidence |

## Runtime copies (outside the repo)

The live services run from `E:/xiaoban-dev` and are updated by copying the
tracked sources:

| Source | Runtime destination |
| --- | --- |
| `server/xiaoban_service.py` and the other `server/*.py` | `E:/xiaoban-dev/workspace/server/` |
| `voice/*.py` | `E:/xiaoban-dev/src/xiaozhi-server/core/handle/` and `core/providers/` (see `docs/architecture/boundaries.md`) |
| `patches/*.patch` | applied to the upstream voice server |
| `firmware/xiaozhi_tutor/boards/` | `E:/xiaoban-dev/firmware/xiaozhi/main/boards/xiaoban-lcd/` |
| `firmware/xiaozhi_tutor/main/` | `E:/xiaoban-dev/firmware/xiaozhi/main/` |
| `firmware/wake_word/` | wake-word sources for the board build |
| `web/xiaoban/` | `E:/xiaoban-dev/workspace/web/xiaoban/` |

## Syncing the repository

1. Edit the local working copy.
2. Run the regression suite (see `README.md`).
3. Export the tracked tree into a clone of the repository and commit:

   ```bash
   python tools/export_repo.py --dest ../Xiaoban-repo
   cd ../Xiaoban-repo && git add -A && git commit -m "..." && git push
   ```

   `tools/export_repo.py` copies the tracked directories, rewrites nothing and
   leaves the excluded paths out; the repository and the working copy stay
   byte-identical for tracked files.

## Hand-off convention (agents)

- One folder per topic: `docs/devlog/<YYYY-MM-DD>-<topic>/README.md`, plus
  `RESULT.md` when the work is finished; keep `before/` backups locally.
- Daily record: `docs/devlog/<YYYY-MM-DD>-log.md`, linked from
  `docs/devlog/INDEX.md`.
- Evidence binaries stay on the operator machine; the Markdown references them
  by their local paths.
- Old paths from before 2026-12-13 (`handoff/`, Chinese file names) are mapped
  in `docs/devlog/MOVED-PATHS.md`.

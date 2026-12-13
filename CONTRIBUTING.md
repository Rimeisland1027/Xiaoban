# Contributing

This is a private project repository, but the conventions below keep it
consistent and keep the daily working copy and the repo in sync.

## Before you change anything

1. Read [`AGENTS.md`](AGENTS.md) (working rules) and the latest entries in
   [`docs/devlog/`](docs/devlog/). Current status lives in Notion; the devlog in
   this repo mirrors it.
2. Back up the files you are about to change. The devlog convention is one
   folder per topic under `docs/devlog/<YYYY-MM-DD>-<topic>/before/` on the
   operator machine; only the Markdown summary is committed.

## Code

- Python 3.12. Install `requirements.txt`; tools that replay audio also need
  `requirements-tools.txt`.
- Run the suite before committing:

  ```bash
  python -B -m unittest discover -s server -v
  ```

- New tests go next to the existing ones in `server/test_*.py`. Resolve voice
  modules through `server/test_paths.py` so the same test works in the working
  copy (`firmware/xiaozhi_tutor/server/`) and in this repository (`voice/`).
- The CI definition is `deploy/ci-tests.yml`; install it as
  `.github/workflows/tests.yml` when the pushing token has the `workflow` scope.
- The voice modules in `voice/` are copied into the upstream voice server.
  Record the corresponding change as a patch in `patches/` so it can be
  re-applied after an upstream update.

## What not to commit

- Binaries, firmware images, model weights, audio caches, databases, textbook
  PDFs, student records.
- Credentials of any kind: tokens, device IDs, server passwords, API keys.
  Use environment variables and `.example` files.

## Documentation

- Repository documents are English; product documents (question rules, design
  notes, devlog) may stay Chinese.
- Put design notes under `docs/design/`, architecture under
  `docs/architecture/`, knowledge-point breakdowns under `docs/knowledge/`, and
  per-day records under `docs/devlog/`.
- When a daily record changes a decision that the current-state page depends
  on, update both.

## Commits

- One logical change per commit, sentence-case summary, body explains the
  "why" and the verification performed.
- Mention explicitly whether the change was verified locally, on the device, or
  not at all.

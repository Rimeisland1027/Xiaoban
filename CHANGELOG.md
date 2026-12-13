# Changelog

All notable changes to this project. Dates are the day the change was verified
locally; device verification is tracked separately in `docs/devlog/`.

## Unreleased

- Repository reorganized into a standard layout with English paths; English
  README, NOTICE, CONTRIBUTING and requirements added.

## 2026-12-13

- Reading-hint audio: 287 pronunciation questions use 280 de-duplicated hint
  clips; wrong answers play only the correct reading. Multi-word questions wait
  about 1.5 s longer when the answer is short.
- Poem coaching: recitation is coached line by line with half-line prompts and
  a hidden-text full recitation; "give me a hint", "I'll do it myself" and
  "next question" are supported. Recitation grading compares pronunciation
  (tones ignored) so homophone ASR errors are not counted as mistakes.
- Review voice commands: "next question", "skip this one", "I already know
  this" do not score or change mastery; "do this one later" moves the question
  to the end of the queue; progress is kept for hints and poem coaching.
- Review invitation boundary: restarting a lesson requires an explicit
  confirmation within 45 s; ambiguous replies are clarified before falling back
  to chat; changing lesson, student or progress invalidates an old confirmation.
- Pre-generated invitation audio: 291 clips covering lesson openings, resume
  prompts, warm-up and daily-review positions; falls back to live TTS on a
  cache miss.

## 2026-12-12

- Per-question listening policy on the voice service: single-character reading
  0.6 s, multi-character reading / judge / choice 1.0 s, math 1.2 s, read-aloud
  1.5 s, English 3.0 s, open questions 3.5 s, ordering / retelling / recitation
  4.5 s. First-speech wait and maximum answer time are configured per type.
- Local semantic completeness: structural answers are probed 1.5 s into a
  pause and end 1 s later when complete; continuation cues and missing points
  extend the wait; explicit "I'm done" commands submit immediately. No changes
  to grading rules.
- Round-screen hints during review: "listening", lightweight "checking" and
  "thinking" states; the current question and reading page are preserved.
- Daily review with FSRS scheduling, proactive review invitations with progress
  on the round screen, warm-up questions plus resume-after-interruption,
  grade/term separation across pages and scheduling, single-question practice
  with hint-and-retry, next-question and a per-session report.
- LAN auto-discovery of the local server from the device.

## 2026-12-11

- Knowledge tree moved to the horizontal structure now used on the local pages.

## 2026-12-10

- Knowledge tree redesigned as a standalone curriculum mind map.

## 2026-12-09

- Knowledge tree page and knowledge-graph details.

## 2026-12-07

- Personal knowledge star map for grade 6; English answer window extended to
  3.5 s with a sentence-completeness probe and a 6 s hard cap.

## 2026-12-06

- Grade 6 (second semester) banks integrated into selection, questions and
  grading; English answer window widened from 650 ms to 2 s.

## 2026-12-05

- Bilingual voice v2 and rebuilt audio cache (619 questions, 364 unique WAVs).

## 2026-12-04

- English question bank live, math figure cards, handwriting prototype removed,
  round-screen Wi-Fi keyboard.

## 2026-12-03

- Full grade-3 Chinese bank integrated (407 questions), screen-text vs
  spoken-text rules, reading cards.

## 2026-12-02

- Firmware rebuild procedure; knowledge-graph T01–T10 work.

## 2026-11-28

- Local migration of the runtime environment (services on the operator machine).

## 2026-11-26

- Reading ASR: homophone-aware grading, longer reading window, playback drain
  before listening resumes.

## 2026-11-23 / 2026-11-22

- Business baseline and board/wake-word baseline.

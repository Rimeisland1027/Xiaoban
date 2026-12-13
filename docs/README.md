# Documentation index

Repository documents are English; product documents keep their original
Chinese because they are written for teachers, parents and the question
authors.

| Path | Contents |
| --- | --- |
| [`architecture/boundaries.md`](architecture/boundaries.md) | Which layers come from upstream, which are ours, and how to restore the voice service and firmware |
| [`architecture/repository-map.md`](architecture/repository-map.md) | Mapping between the operator working copy and this repository |
| [`design/question-design-spec.md`](design/question-design-spec.md) | Question authoring rules: one cognitive action per item, screen text vs spoken text, evidence types |
| [`design/voice-spec.md`](design/voice-spec.md) | Voice generation rules |
| [`design/voice-spec-v2.md`](design/voice-spec-v2.md) | Voice generation v2 (bilingual reference audio) |
| [`design/ui-guidelines.md`](design/ui-guidelines.md) | Round-screen and web UI guidelines |
| [`design/knowledge-graph-guide.md`](design/knowledge-graph-guide.md) | Knowledge graph implementation guide |
| [`design/english-voice-rules.md`](design/english-voice-rules.md) | English audio generation and debugging rules |
| [`design/english-g3s-review-checklist.md`](design/english-g3s-review-checklist.md) | Grade-3 English question review checklist |
| [`design/yuwen-g3s-copy-list.md`](design/yuwen-g3s-copy-list.md) | Grade-3 Chinese spoken-copy list |
| [`knowledge/`](knowledge/) | Knowledge-point breakdown for Chinese, math and English (grade 3, first semester) |
| [`questions/yuwen-g3s/`](questions/yuwen-g3s/) | Question-by-question review of the grade-3 Chinese bank |
| [`hardware/assembly.md`](hardware/assembly.md) | Hardware assembly notes |
| [`devlog/`](devlog/) | Daily development log and per-topic hand-offs (content in Chinese) |

## Devlog

`devlog/INDEX.md` lists every daily log and topic folder. The operator working
copy keeps the same content under its original `handoff/` directory; the
mapping is in [`architecture/repository-map.md`](architecture/repository-map.md).

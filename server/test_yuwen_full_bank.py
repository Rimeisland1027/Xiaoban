"""Regression checks for the integrated authored Chinese full-book bank."""

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import xiaoban_service as service
from test_paths import first_existing, source_file, voice_dir, voice_module


ROOT = Path(__file__).resolve().parents[1]
FULL_BANK = ROOT / "knowledge_base/yuwen_g3s_full.json"


class FullBankContractTests(unittest.TestCase):
    def test_runtime_bank_counts_and_contract(self):
        bank = json.loads(FULL_BANK.read_text(encoding="utf-8"))["unit"]
        questions = [
            question
            for lesson in bank["lessons"]
            for period in lesson["periods"]
            for module in period["modules"]
            for question in module["questions"]
        ]
        self.assertEqual(len(questions), 407)
        self.assertEqual(len({question["qid"] for question in questions}), 407)
        self.assertEqual(
            dict(Counter(question["unit_no"] for question in questions)),
            {1: 46, 2: 55, 3: 66, 4: 43, 5: 21, 6: 67, 7: 42, 8: 67},
        )
        self.assertEqual(
            Counter(question["evaluation_mode"] for question in questions),
            {
                "reading": 249,
                "llm_semantic": 135,
                "manual_audio": 23,
            },
        )
        self.assertFalse(any(question["task_type"] == "书写" for question in questions))
        recitations = [
            question for question in questions if question["task_type"] == "背诵"
        ]
        self.assertEqual(len(recitations), 12)
        self.assertTrue(
            all(question["spoken_text"].startswith("请你背诵") for question in recitations)
        )
        comparisons = {
            question["qid"]: question for question in questions
            if question["task_type"] == "比较"
        }
        self.assertEqual(len(comparisons), 12)
        for qid, question in comparisons.items():
            self.assertLessEqual(question["spoken_text"].count("？"), 2, qid)
            self.assertNotIn("甲：", question["spoken_text"], qid)
            self.assertNotIn("乙：", question["spoken_text"], qid)
        for question in questions:
            self.assertTrue(question["stem"])
            self.assertTrue(question["spoken_text"])
            self.assertTrue(question["answer"])
            self.assertTrue(question["criteria"])
            self.assertEqual(question["response_mode"], "audio")
            if question["evaluation_mode"] == "reading":
                self.assertTrue(question["reading"])

    def test_voice_copy_is_child_facing_and_bounded(self):
        authored = json.loads(
            source_file("yuwen_g3s/question_bank.json").read_text(encoding="utf-8")
        )
        overrides = json.loads(
            source_file("yuwen_g3s/voice_copy_overrides.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(len(overrides), 142)
        questions = {question["qid"]: question for question in authored["questions"]}
        for row in overrides:
            question = questions[row["qid"]]
            self.assertEqual(
                question["presentation"]["screen_text"], row["screen_text"]
            )
            self.assertEqual(
                question["presentation"]["spoken_text"], row["spoken_text"]
            )
        forbidden = (
            "人物线索", "情节整理", "材料：", "本题", "供比较", "文字故事卡",
            "资料卡", "候选：", "备选：", "判断依据", "直接依据", "概括",
            "表达效果", "甲：", "乙：", "转写", "判分", "自动判", "语义",
            "缓存", "接口", "知识图谱", "音频能力",
        )
        for question in questions.values():
            spoken = question["presentation"]["spoken_text"]
            self.assertLessEqual(spoken.count("？"), 2, question["qid"])
            self.assertEqual(question["response_mode"], "audio", question["qid"])
            for term in forbidden:
                self.assertNotIn(term, spoken, question["qid"])


class FullBankServiceTests(unittest.TestCase):
    def _load(self, card_dir):
        return patch.multiple(
            service,
            KB_PATH=str(ROOT / "knowledge_base/yuwen_g3s_unit1.json"),
            ENGLISH_KB_PATH=str(ROOT / "knowledge_base/yingyu_pep_g3s_unit1.json"),
            MATH_KB_PATH=str(ROOT / "knowledge_base/shuxue_rj_g3s_unit1.json"),
            AUTHORED_YUWEN_KB_PATH=str(FULL_BANK),
            PINYIN_PATH=str(ROOT / "server/pinyin_map.json"),
            CARD_DIR=str(card_dir),
            DEBUG_DEVICE="test-device",
        )

    def test_all_full_bank_questions_are_in_debug_catalog(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp):
            service.load_kb()
            full_qids = {
                question["qid"]
                for lesson in service._lessons
                if lesson["lesson_id"].startswith("YW3S-FULL-")
                for period in lesson["periods"]
                for module in period["modules"]
                for question in module["questions"]
            }
            self.assertEqual(len(full_qids), 407)
            self.assertTrue(full_qids.issubset(service._qindex))
            catalog = {row["qid"]: row for row in service.debug_questions()}
            self.assertTrue(full_qids.issubset(catalog))
            self.assertEqual(catalog["YW3S-V2-C001"]["period_label"], "第 1 课时")
            self.assertEqual(
                catalog["YW3S-V2-C001"]["evaluation_mode"], "llm_semantic"
            )

    def test_debug_claim_uses_spoken_text_and_reading_card(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp), patch.multiple(
            service, _debug_run=None
        ):
            service.load_kb()
            for qid in ("YW3S-V2-C001", "YW3S-V2-L01-R01", "YW3S-V2-L03-R06"):
                with self.subTest(qid=qid):
                    question = service._qindex[qid]
                    run = service.queue_debug_question(qid)
                    payload, code = service.dispatch_debug_action(
                        "test-device", {"id": run["id"], "action": "claim"}
                    )
                    self.assertEqual(code, 200)
                    self.assertEqual(payload["qid"], qid)
                    self.assertEqual(payload["say"], question["_spoken_text"])
                    if question["type"] == "reading":
                        self.assertTrue(payload["card_url"])

    def test_screen_context_and_spoken_question_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp), patch.multiple(
            service, _debug_run=None
        ):
            service.load_kb()
            question = service._qindex["YW3S-V2-C068"]
            run = service.queue_debug_question("YW3S-V2-C068")
            payload, code = service.dispatch_debug_action(
                "test-device", {"id": run["id"], "action": "claim"}
            )
            self.assertEqual(code, 200)
            self.assertEqual(payload["display_text"], question["screen_text"])
            self.assertEqual(payload["say"], question["spoken_text"])
            self.assertIn("故事一", payload["display_text"])
            self.assertNotIn("故事一", payload["say"])

    def test_all_questions_use_oral_response(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp):
            service.load_kb()
            manual_audio = service._qindex["YW3S-V2-C006"]
            self.assertTrue(all(
                question["response_mode"] == "audio"
                for question in service._qindex.values()
                if question["qid"].startswith("YW3S-V2-")
            ))
            self.assertEqual(service.judge(manual_audio, "任何口头答案"), "unscorable")

    def test_semantic_evaluator_result_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp):
            service.load_kb()
            question = service._qindex["YW3S-V2-C001"]
            with patch.object(service.rubric_eval, "evaluate", return_value="fuzzy") as evaluate:
                self.assertEqual(service.judge(question, "向老师问好"), "fuzzy")
                evaluate.assert_called_once_with(question, "向老师问好")

    def test_full_book_unit_can_start_formal_review(self):
        with tempfile.TemporaryDirectory() as tmp, self._load(tmp), patch.multiple(
            service, DB_PATH=str(Path(tmp) / "review.db"), _start_qid=None
        ):
            service.load_kb()
            service.init_db()
            service.set_selection("YW3S-FULL-L001", 1, "test")
            payload = service.start_review()
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["lesson_title"], "大青树下的小学")
            self.assertEqual((payload["index"], payload["total"]), (1, 15))
            self.assertEqual(
                service.get_session()["modules"],
                [
                    question["qid"]
                    for module in service.period_modules(
                        service.find_lesson("YW3S-FULL-L001"), 1
                    )
                    for question in module["questions"]
                ],
            )


if __name__ == "__main__":
    unittest.main()

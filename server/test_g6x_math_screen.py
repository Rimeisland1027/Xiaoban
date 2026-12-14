"""Sixth-grade questions must show their question, not only 请听题。"""

import json
from pathlib import Path
import unittest

import xiaoban_service as service


ROOT = Path(__file__).resolve().parents[1]
MATH_BANK = ROOT / "knowledge_base/shuxue_g6x_v13.json"
ENGLISH_BANK = ROOT / "knowledge_base/yingyu_g6x_v13.json"


class G6xScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        service.load_kb()

    def _bank_questions(self, path):
        unit = json.loads(path.read_text(encoding="utf-8"))["unit"]
        return [
            question
            for lesson in unit["lessons"]
            for period in lesson["periods"]
            for module in period["modules"]
            for question in module["questions"]
            if question.get("status") != "excluded"
        ]

    def test_math_bank_has_screen_text_for_every_active_question(self):
        questions = self._bank_questions(MATH_BANK)
        self.assertEqual(len(questions), 200)
        for question in questions:
            with self.subTest(qid=question["qid"]):
                screen = question["presentation"].get("screen_text", "")
                self.assertTrue(screen.strip())
                self.assertFalse(screen.startswith("N/A"))
                self.assertNotIn("纯听题", screen)
                self.assertNotEqual(screen.strip(), "请听题。")

    def test_english_bank_has_screen_text_for_every_active_question(self):
        questions = self._bank_questions(ENGLISH_BANK)
        self.assertEqual(len(questions), 164)
        for question in questions:
            with self.subTest(qid=question["qid"]):
                screen = question["presentation"].get("screen_text", "")
                self.assertTrue(screen.strip())
                self.assertFalse(screen.startswith("N/A"))
                self.assertNotIn("纯听题", screen)
                self.assertNotEqual(screen.strip(), "请听题。")

    def test_payload_shows_the_question_for_all_sixth_grade_math(self):
        math = [
            question for question in service._qindex.values()
            if question.get("_book") == service.grade6_review.BOOK
            and question.get("_subject") == "数学"
        ]
        self.assertEqual(len(math), 200)
        for question in math:
            with self.subTest(qid=question["qid"]):
                payload = service.question_payload(question)
                self.assertTrue(payload["display_text"].strip())
                self.assertNotEqual(payload["display_text"].strip(), "请听题。")
        payload = service.question_payload(service._qindex["MA6X-01-Q01"])
        self.assertIn("127℃", payload["display_text"])
        self.assertIn("夜间的温度应该怎样记", payload["display_text"])

    def test_payload_shows_the_question_for_all_sixth_grade_english(self):
        english = [
            question for question in service._qindex.values()
            if question.get("_book") == service.grade6_review.BOOK
            and question.get("_subject") == "英语"
        ]
        self.assertEqual(len(english), 164)
        for question in english:
            with self.subTest(qid=question["qid"]):
                payload = service.question_payload(question)
                self.assertTrue(payload["display_text"].strip())
                self.assertNotEqual(payload["display_text"].strip(), "请听题。")
        payload = service.question_payload(service._qindex["EN6X-U1-01-1"])
        self.assertIn("How tall are you?", payload["display_text"])
        self.assertIn("你会怎么用英语回答", payload["display_text"])

    def test_english_listening_items_show_only_chinese_question(self):
        expected = {
            "EN6X-U1-03-5": ("谁的尺子更长？用中文说。", "My ruler is longer than yours."),
            "EN6X-U1-06-5": ("哪个动物更小？用中文说。", "The mouse is smaller than the cat."),
            "EN6X-U2-06-3": ("他什么时候看的球赛？用中文说。", "I watched a football game last night."),
            "EN6X-U2-06-4": ("他们什么时候去看望了祖父母？用中文说。", "We visited our grandparents last weekend."),
        }
        for qid, (screen, heard) in expected.items():
            with self.subTest(qid=qid):
                question = service._qindex[qid]
                payload = service.question_payload(question)
                self.assertEqual(payload["display_text"], screen)
                self.assertNotIn(heard, payload["display_text"])
                self.assertIn(heard, service.speech_stem(question))

    def test_payload_falls_back_to_spoken_stem_if_screen_text_is_missing(self):
        for qid in ("MA6X-01-Q01", "EN6X-U1-01-1"):
            with self.subTest(qid=qid):
                question = service._qindex[qid]
                without_screen = dict(question, screen_text="")
                payload = service.question_payload(without_screen)
                self.assertEqual(payload["display_text"], question["stem"])
                self.assertNotEqual(payload["display_text"].strip(), "请听题。")


if __name__ == "__main__":
    unittest.main()

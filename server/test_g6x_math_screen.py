"""Sixth-grade math questions must show their question, not only 请听题。"""

import json
from pathlib import Path
import unittest

import xiaoban_service as service


ROOT = Path(__file__).resolve().parents[1]
MATH_BANK = ROOT / "knowledge_base/shuxue_g6x_v13.json"


class G6xMathScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        service.load_kb()

    def test_math_bank_has_screen_text_for_every_active_question(self):
        unit = json.loads(MATH_BANK.read_text(encoding="utf-8"))["unit"]
        questions = [
            question
            for lesson in unit["lessons"]
            for period in lesson["periods"]
            for module in period["modules"]
            for question in module["questions"]
            if question.get("status") != "excluded"
        ]
        self.assertEqual(len(questions), 200)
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

    def test_payload_falls_back_to_spoken_stem_if_screen_text_is_missing(self):
        question = service._qindex["MA6X-01-Q01"]
        without_screen = dict(question, screen_text="")
        payload = service.question_payload(without_screen)
        self.assertEqual(payload["display_text"], question["stem"])
        self.assertNotEqual(payload["display_text"].strip(), "请听题。")


if __name__ == "__main__":
    unittest.main()

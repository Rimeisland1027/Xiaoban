"""Regression tests for the full-book math oral rubric."""
from pathlib import Path
import unittest
from unittest.mock import patch

import knowledge_curriculum
import xiaoban_service as service


ROOT = Path(__file__).resolve().parents[1] / "knowledge_base"


class AuthoredMathTests(unittest.TestCase):
    def test_load_and_grade_through_normal_entry_point(self):
        legacy_path = ROOT / "shuxue_rj_g3s_unit1.json"
        full_path = ROOT / "shuxue_rj_g3s_full.json"
        with patch.multiple(service, KB_PATH=str(ROOT / "yuwen_g3s_unit1.json"),
                            ENGLISH_KB_PATH=str(ROOT / "yingyu_pep_g3s_unit1.json"),
                            MATH_KB_PATH=str(legacy_path),
                            AUTHORED_YUWEN_KB_PATH=str(ROOT / "yuwen_g3s_full.json"),
                            AUTHORED_MATH_KB_PATH=str(full_path)):
            service.load_kb()
            questions = [q for q in service._qindex.values() if q["qid"].startswith("MATH3S-FULL-")]
            self.assertEqual(len(questions), 104)
            self.assertEqual(sum(q["_evaluation_mode"] == "math_number" for q in questions), 47)
            with patch.object(service.rubric_eval, "evaluate", return_value="fuzzy") as semantic:
                for q in questions:
                    if q["_evaluation_mode"] == "math_number":
                        with self.subTest(qid=q["qid"]):
                            self.assertEqual(service.judge(q, str(q["numeric_answer"]["value"])), "good")
                            self.assertEqual(service.judge(q, q["answer"]), "good")
                q = service._qindex["MATH3S-FULL-01-Q04"]
                cases = {
                    "240": "good", "二百四十": "good", "二百四": "good",
                    "嗯，是二百四十分钟呀": "good", "２４０分": "good",
                    "24": "weak", "204": "weak", "240秒": "weak", "-240": "weak",
                    "不知道": "unclear", "": "unclear",
                }
                for answer, expected in cases.items():
                    with self.subTest(answer=answer):
                        self.assertEqual(service.judge(q, answer), expected)
                semantic.assert_not_called()
                self.assertEqual(service.judge(q, "不是240，是24分钟"), "fuzzy")
                semantic.assert_called_once_with(q, "不是240，是24分钟")
                self.assertTrue(service.speech_hint(q))
                self.assertTrue(service.speech_explanation(q))


    def test_new_math_periods_are_available_to_knowledge_service(self):
        periods = knowledge_curriculum.load_periods(ROOT)
        keys = [key for key in periods if key[0].startswith("MATH3S-FULL-")]
        self.assertEqual(len(keys), 26)
        self.assertEqual(sum(len(periods[key]) for key in keys), 104)
        self.assertIn("MATH3S-FULL-01-Q04", periods[("MATH3S-FULL-01", 2)])

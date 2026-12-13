"""年级学期分开：网页筛选所用接口，以及复习排课不跨册。"""
import json
from unittest import TestCase
from unittest.mock import patch
from urllib.request import Request, urlopen

import curriculum_book as cb
import knowledge_store as store
import publish_g6x_curriculum as catalogue
import test_knowledge_identity as base
import xiaoban_service as tutor


class BookIds(TestCase):
    def test_codes(self):
        for text, book in (("三年级上册", "g3s"), ("六年级下册", "g6x"), ("YW-G3S-U1-L01", "g3s"),
                           ("EN3S-R1-02-1", "g3s"), ("MATH6X-01-P1", "g6x"), ("yw6x.k001", "g6x"),
                           ("en.g3s.u1.01", "g3s"), ("math.g3s.u1.l01.m1", "g3s"),
                           ("YW6X-FULL-L05", "g6x"), ("L05-P1-M1-Q4", None), ("wrong", None)):
            self.assertEqual(cb.of(text), book, text)
        self.assertEqual(cb.describe("g6x")["label"], "六年级下册")
        self.assertIsNone(cb.describe("g9x"))
        self.assertEqual([b["id"] for b in cb.listing(["g6x", "g3s", None, "g6x"])], ["g3s", "g6x"])

    def test_every_lesson_and_question(self):
        tutor.load_kb()
        for lesson in tutor._lessons:
            self.assertEqual(tutor.lesson_book(lesson), cb.of(lesson["book"]), lesson["lesson_id"])
        for qid, q in tutor._qindex.items():
            self.assertEqual(cb.of(qid), cb.of(q["_book"]), qid)


class Service(TestCase):
    """8092 的选课和单题列表按册筛选。"""
    @classmethod
    def setUpClass(cls):
        from http.server import ThreadingHTTPServer
        from threading import Thread
        tutor.load_kb()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), tutor.Handler)
        Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d" % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path):
        with urlopen(Request(self.url + path), timeout=10) as response:
            return json.load(response)

    def test_lessons(self):
        everything = self.get("/api/lessons")
        self.assertEqual([b["id"] for b in everything["books"]], ["g3s", "g6x"])
        six = self.get("/api/lessons?book=g6x")["lessons"]
        three = self.get("/api/lessons?book=g3s")["lessons"]
        self.assertEqual(len(six) + len(three), len(everything["lessons"]))
        self.assertTrue(six and all(x["book_id"] == "g6x" and x["grade"] == "六年级" and x["term"] == "下册" for x in six))
        self.assertTrue(three and all(x["book"] == "三年级上册" for x in three))

    def test_debug_questions(self):
        with patch.object(tutor, "DEBUG_DEVICE", "dev"):
            data = self.get("/api/local-debug/questions?book=g3s")
        self.assertEqual([b["id"] for b in data["books"]], ["g3s", "g6x"])
        self.assertTrue(data["questions"] and all(q["book_id"] == "g3s" for q in data["questions"]))
        with patch.object(tutor, "DEBUG_DEVICE", "dev"):
            everything = self.get("/api/local-debug/questions")["questions"]
        self.assertTrue(all(q["book_id"] in ("g3s", "g6x") for q in everything))
        self.assertEqual(len(data["questions"]), sum(q["book_id"] == "g3s" for q in everything))


class Knowledge(TestCase):
    """8096 星图、知识树、复习计划按册分开。"""
    def setUp(self):
        a = self.a = base.IdentityTests()
        a.setUp()
        self.addCleanup(a.doCleanups)
        catalogue.publish_all(a.db)
        with store.connect(a.db) as db:
            db.execute("""INSERT INTO kg_point VALUES ('zh.g3s.u1.l01.ba','认读','chinese','拼音',
                          'pronunciation','三上认读','YW-G3S-U1-L01-P1',1,1)""")
        self.student = a.student(a.guardian, "学生")
        self.enterContext(patch.object(tutor, "CARD_DIR", str(a.db.parent / "cards")))
        self.time = self.enterContext(patch("knowledge_identity.now_ms", return_value=1800000000000))

    def local(self, route):
        code, out = self.a.call("/local" + route)
        self.assertEqual(code, 200, out)
        return out

    def test_outline(self):
        whole = self.local("/outline")
        self.assertIn("zh.g3s.u1.l01.ba", whole["titles"])
        self.assertIn("yw6x.k001", whole["titles"])
        three = self.local("/outline?book=g3s")
        self.assertEqual(list(three["titles"]), ["zh.g3s.u1.l01.ba"])
        self.assertEqual(three["book"], "三年级上册")
        self.assertEqual([s["id"] for s in three["subjects"]], ["chinese"])
        six = self.local("/outline?book=g6x")
        self.assertNotIn("zh.g3s.u1.l01.ba", six["titles"])
        self.assertFalse(any(u["title"].startswith("六下") for s in six["subjects"] for u in s["units"]))
        self.assertTrue(all(cb.of(r["source"]) == "g6x" for r in six["relations"]))
        self.assertEqual([b["id"] for b in six["books"]], ["g3s", "g6x"])
        self.assertEqual(self.a.call("/local/outline?book=x")[0], 400)

    def test_graph_and_course_warmup(self):
        a = self.a
        a.call("/device/single-start", a.device, dict(run_id="r", qid="YW6X-L01-R1"))
        a.call("/device/single-answer", a.device, dict(run_id="r", text="错", verdict="wrong"))
        graph = "/students/" + self.student + "/graph"
        six = self.local(graph + "?book=g6x")
        three = self.local(graph + "?book=g3s")
        self.assertEqual(six["stats"]["attempt_count"], 1)
        self.assertTrue(any(n.get("kp_id") == "yw6x.k001" for n in six["nodes"]))
        self.assertEqual((three["stats"]["attempt_count"], three["visible_knowledge_count"]), (0, 0))
        self.assertEqual(three["book"], "g3s")
        self.time.return_value += 600001
        with patch("course_plan.local_selection", return_value=(("YW-G3S-U1-L01", 1), None)):
            plan = a.call("/device/course", a.device, dict(mode="preview"))[1]
            self.assertEqual(plan["due"], 0)
            self.assertEqual(a.call("/device/course", a.device, dict(mode="wrong"))[1]["say"],
                             "目前没有需要重练的错题。")
        with patch("course_plan.local_selection", return_value=(("YW6X-FULL-L05", 1), None)):
            self.assertEqual(a.call("/device/course", a.device, dict(mode="preview"))[1]["due"], 1)
            self.assertEqual(a.call("/device/course", a.device, dict(mode="wrong"))[1]["qid"], "YW6X-L01-R1")

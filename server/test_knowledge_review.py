import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
from pathlib import Path
import re
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

import knowledge_catalog as catalog
import knowledge_mastery as mastery
import knowledge_review as review
import knowledge_store as store
import test_knowledge_identity as base
from test_paths import first_existing, source_file, voice_dir, voice_module


class MasteryTests(unittest.TestCase):
    def test_guide_examples_and_precision(self):
        score = mastery.score_after
        self.assertEqual(score(500000, 10000, "correct"), 600000)
        self.assertEqual(score(600000, 10000, "incorrect"), 510000)
        self.assertEqual(score(500000, 10000, "incorrect"), 425000)
        self.assertEqual([score(500000, w, "correct") for w in (6000,4000)], [560000,540000])
        self.assertEqual(score(500000, 10000, "unassessed"), 500000)
        self.assertEqual(score(10, 10000, "incorrect"), 9)
        self.assertEqual(score(1000000, 10000, "correct"), 1000000)
        self.assertEqual(score(0, 10000, "incorrect"), 0)
        for weight in (0, True, 10001, 0.5):
            with self.assertRaises(ValueError):
                score(500000, weight, "correct")

    def test_thresholds_and_evidence(self):
        self.assertEqual(mastery.mastery_status(None, 0), ("unassessed",False))
        for score, level in [(0,"weak"), (499999,"weak"), (500000,"consolidating"),
                             (749999,"consolidating"), (750000,"proficient"),
                             (899999,"proficient"), (900000,"high")]:
            self.assertEqual(mastery.mastery_status(score, 2), (level, False))
            self.assertEqual(mastery.mastery_status(score, 3), (level, True))


class FormalTests(unittest.TestCase):
    setUp = base.IdentityTests.setUp
    student = base.IdentityTests.student
    select = base.IdentityTests.select
    call = base.IdentityTests.call

    def prepare(self, mapped=True):
        settings = patch.multiple(review.tutor, CARD_DIR=str(self.db.parent / "cards"), DB_PATH=str(self.db))
        settings.start()
        self.addCleanup(settings.stop)
        if mapped:
            with store.connect(self.db) as db:
                catalog.publish(db, json.loads(catalog.PILOT.read_text(encoding="utf-8")), catalog.load_periods())
        self.sid = self.select(self.student(self.guardian, "A"))[1]["selection_id"]
        status, _ = self.call("/device/start", self.device, {"selection_id": self.sid})
        self.assertEqual(status, 200)
        return self.question()

    def question(self):
        status, data = self.call("/device/question", self.device, {"session_id": self.sid})
        self.assertEqual(status, 200, data)
        return data

    def answer(self, question, text, credential=None):
        payload = {k: question[k] for k in ("session_id","attempt_id","qid")}
        return self.call("/device/answer", credential or self.device, dict(payload, text=text))

    def test_concurrent_retry_touch_and_same_question_new_attempt(self):
        first = self.prepare()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.answer(first,"jiāo"), range(2)))
        self.assertEqual(results[0], results[1])
        status, retry = results[0]
        self.assertEqual(status, 200)
        self.assertEqual(retry["qid"], first["qid"])
        self.assertNotEqual(retry["attempt_id"], first["attempt_id"])
        self.assertEqual(self.answer(first,"坝")[0], 409)
        status, choice = self.answer(retry,"坝")
        self.assertEqual(choice, self.question() | {"say":choice["say"], "knowledge_status":"mapped"})
        self.assertEqual(self.answer(choice,"我选C")[0], 200)
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT attempt_count,correct_count,mastery_score FROM kg_user_knowledge WHERE kp_id LIKE '%.ba'").fetchone(), (2,1,540000))
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (3,))

    def test_complete_lesson_and_replay_final_response(self):
        out = self.prepare()
        for index in range(20):
            q = review.tutor._qindex[out["qid"]]
            readings = review.tutor.reading_items(q)
            answer = " ".join(item[0] for item in readings) if readings else q["answer"]
            status, following = self.answer(out, answer)
            self.assertEqual(status, 200)
            self.assertEqual(self.answer(out, answer), (status, following))
            if following.get("qid") == q["qid"]:
                status, following = self.answer(following, answer)
                self.assertEqual(status, 200)
            self.assertEqual(bool(following.get("done")), index == 19)
            out = following
        self.assertIsNone(self.call("/device/session", self.device)[1]["session"])
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(DISTINCT qid) FROM kg_review_record").fetchone(), (20,))
            self.assertEqual(db.execute("SELECT count(*) FROM kg_user_knowledge").fetchone(), (18,))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_atomic_failure_recovery_and_no_mapping(self):
        first = self.prepare(False)
        with store.connect(self.db) as db:
            db.execute("""CREATE TRIGGER fail_receipt BEFORE INSERT ON kg_review_receipt
                          BEGIN SELECT RAISE(ABORT,'fixture'); END""")
        self.assertEqual(self.answer(first,"坝")[0], 503)
        self.assertEqual(self.question(), first)
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (0,))
            db.execute("DROP TRIGGER fail_receipt")
        status, out = self.answer(first,"坝")
        self.assertEqual((status,out["knowledge_status"]), (200,"unmapped"))
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT mapping_version FROM kg_review_record").fetchone(), (None,))
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_event").fetchone(), (0,))

    def test_silence_skip_cancel_and_device_isolation(self):
        first = self.prepare()
        self.assertEqual(self.answer(first,"坝",self.other_device)[0], 404)
        with patch.object(review.tutor, "evaluate_answer", side_effect=RuntimeError("fixture")):
            self.assertEqual(self.answer(first,"坝")[0], 503)
        status, after = self.answer(first,"")
        self.assertEqual((status,after["knowledge_status"]), (200,"unassessed"))
        status, after = self.answer(after,"下一题")
        self.assertEqual(self.call("/device/cancel",self.device,{"session_id":self.sid})[0], 200)
        self.assertEqual(self.answer(after,"我选C")[0], 409)
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (0,))

    def test_split_database_and_resumed_card(self):
        first = self.prepare()
        binding = self.db.parent / "bindings.json"
        binding.write_text(json.dumps({"MAC": {"client_id": "uuid", "token": self.device["token"]}}))
        self.assertEqual(self.question()["attempt_id"], first["attempt_id"])
        with store.connect(self.db) as db:
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect(self.db.parent / "knowledge.db")) as replica:
                db.backup(replica)
        with patch.dict(review.tutor.os.environ, XIAOBAN_KG_BINDINGS=str(binding)), patch.object(
                review.tutor, "DB_PATH", str(self.db.parent / "legacy.db")):
            screen = {}
            review.tutor.personal_card("uuid", screen)
            self.assertEqual(screen["card"], 1)
            self.assertGreater(screen["rev"], 1000000000)
            self.assertTrue(screen["card_url"].endswith(first["card_url"]))

    def test_voice_reconnect_display_and_lost_response(self):
        first = self.prepare()
        root = Path(__file__).resolve().parents[1]
        path = voice_module("knowledgeVoice.py")
        spec = importlib.util.spec_from_file_location("knowledge_voice_test", path)
        voice = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(voice)
        binding = self.db.parent / "bindings.json"
        proof = base64.urlsafe_b64encode(b"k" * 32).decode().rstrip("=")
        binding.write_text(json.dumps(
            {"MAC": {"client_id": "uuid", "token": self.device["token"], "proof": proof}}))
        flow = SimpleNamespace(re=re,TUTOR_WORDS=("开始复习",),WAKE_WORDS=("小伴",),
                               CONFIRM_YES=("对",),NO_WORDS=("不",),_speak=AsyncMock())
        verify = Mock(return_value=True)
        issued = int(time.time())
        conn = SimpleNamespace(headers={"device-id":"MAC","client-id":"uuid","authorization":"Bearer WS",
                                        "x-xiaoban-proof": f"v1.{issued}."
                                                           + voice.proof_signature(proof, "MAC", "uuid", issued)},
                               server=SimpleNamespace(auth=SimpleNamespace(verify_token=verify)))
        with patch.dict(voice.os.environ, XIAOBAN_KG_BINDINGS=str(binding)), patch.object(voice,"BASE",self.url+"/device"):
            verify.return_value = False
            self.assertFalse(asyncio.run(voice.handle(conn,"开始复习",flow)))
            verify.return_value = True
            self.assertTrue(asyncio.run(voice.handle(conn,"开始复习",flow)))
            self.assertEqual(conn.kg_turn,first["attempt_id"])
            screen = {}
            review.tutor.personal_card("uuid",screen)
            self.assertEqual(screen["card"],1)
            self.assertEqual(set(screen),{"ok","auto","rev","card","card_url","text"})
            self.assertTrue(screen["card_url"].endswith(first["card_url"]))
            original = voice.request
            def lost(*args):
                original(*args)
                raise TimeoutError("response lost")
            with patch.object(voice,"request",side_effect=lost):
                asyncio.run(voice.handle(conn,"坝",flow))
            asyncio.run(voice.handle(conn,"再试一次",flow))
            self.assertEqual(conn.tutor_qid, self.question()["qid"])
            self.assertNotEqual(conn.kg_turn, first["attempt_id"])
            self.assertIn("C",flow._speak.await_args.args[2])
            review.tutor.personal_card("uuid",screen)
            self.assertEqual(screen["card"],0)
            asyncio.run(voice.handle(conn,"我选C",flow))
        with store.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (2,))

"""Exercise both local voice paths against an isolated knowledge service."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import knowledge_graph as graph
import knowledge_store as store
import publish_g6x_curriculum as catalogue
import test_knowledge_identity as base
import xiaoban_service as tutor
from test_paths import first_existing, source_file, voice_dir, voice_module


class StarSync(unittest.TestCase):
    def setUp(self):
        api = self.api = base.IdentityTests()
        api.setUp()
        self.addCleanup(api.doCleanups)
        self.student = api.student(api.guardian, "测试")
        catalogue.publish_all(api.db)
        self.enterContext(patch.multiple(tutor, DB_PATH=str(api.db.parent/"review.db"),
                                         CARD_DIR=str(api.db.parent/"cards")))
        tutor.init_db()
        tutor.load_kb()
        path = voice_module("tutorFlow.py")
        spec = importlib.util.spec_from_file_location("star_flow", path)
        flow = self.flow = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"core.handle.sendAudioHandle": MagicMock(),
                                      "core.providers.tts.dto.dto": MagicMock()}):
            spec.loader.exec_module(flow)
        self.enterContext(patch.dict(os.environ, XIAOBAN_KG_BINDINGS="test"))
        flow._knowledge_handle = AsyncMock(return_value=False)
        flow._speak = AsyncMock()
        flow._play_debug = AsyncMock(return_value=True)
        flow._post = lambda route, data: tutor.start_review() if route == "/start" else tutor.answer(data["text"])

        async def bridge(conn, route, data):
            status, response = api.call("/device"+route, api.device, data)
            self.assertEqual(status, 200, response)
            return response
        flow._record_local_debug = bridge

    def test_lesson_then_single(self):
        flow, api = self.flow, self.api
        conn = SimpleNamespace(tutor_stage="confirm", logger=MagicMock(), close=AsyncMock(),
                               stop_event=asyncio.Event())
        tutor.set_selection("YW6X-FULL-L01", 1)
        asyncio.run(flow.tutor_handle(conn, "对"))
        self.assertEqual(conn.tutor_qid, "YW6X-L01-R1")
        run = conn.star_run
        asyncio.run(flow.tutor_handle(conn, "再说一遍"))
        self.assertEqual(conn.star_run, run)
        asyncio.run(flow.tutor_handle(conn, "眨眼 元宵"))
        self.assertNotEqual(run, conn.star_run)
        q = tutor._qindex["YW6X-L01-R1"]
        def debug(conn, run, action, **kw):
            return tutor.debug_answer(q, {}, kw["text"]) if action=="answer" else {"ok":True}
        conn.tutor_debug_id = "test-single"
        conn.kg_debug_record = True
        conn.tutor_debug_busy = False
        flow._debug_action = AsyncMock(side_effect=debug)
        api.call("/device/single-start", api.device, {"qid":q["qid"],"run_id":"test-single"})
        asyncio.run(flow._tutor_debug_answer(conn, "大象 天空"))
        with store.connect(api.db) as db:
            data = graph.detail(db, self.student, "yw6x.k001")
            self.assertEqual([r["verdict"] for r in data["recent"]], ["wrong","good"])
            self.assertEqual(data["point"]["attempt_count"],2)
            self.assertEqual(data["point"]["mastery_score"],51)

    def test_voice_preserves_full_answer_containing_repeat(self):
        key = "YW3S-V2-S025"
        text = tutor._qindex[key]["answer"]
        conn = SimpleNamespace(tutor_stage="review", tutor_qid=key, logger=MagicMock())
        with patch.object(self.flow, "_post", return_value={"ok": True, "qid": key}) as post:
            asyncio.run(self.flow.tutor_handle(conn, text))
        post.assert_called_once_with("/answer_text", {"text": text})

    def test_retry_and_unassessed(self):
        api = self.api
        for verdict in ("assisted","partial","unclear","unscorable","skipped"):
            data = {"run_id":verdict, "qid":"MA6X-01-Q01"}
            self.assertEqual(api.call("/device/single-start",api.device,data)[0],200)
            payload = dict(run_id=verdict, text="摄氏度", first_answer="负一百八十三", verdict=verdict)
            for _ in range(2):
                self.assertEqual(api.call("/device/single-answer",api.device,payload)[0],200)
            self.assertEqual(api.call("/device/single-answer",api.other_device,payload)[0],404)
        with store.connect(api.db) as db:
            records = db.execute("SELECT response_json FROM kg_review_receipt").fetchall()
            self.assertEqual(len(records),2)
            self.assertEqual(json.loads(records[0][0])["first_answer"],"负一百八十三")
            self.assertEqual(json.loads(records[0][0])["followup_answer"],"摄氏度")
            self.assertEqual(graph.summary(db,self.student,[])["attempt_count"],2)
            self.assertTrue(all(p["mastery_score"]==50 for p in graph.points(db,self.student)))

"""The last STT bubble must not carry over into a tutor prompt."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch


class ReviewDisplay(unittest.IsolatedAsyncioTestCase):
    async def test_clear_previous_user_before_prompt(self):
        path = Path(__file__).resolve().parents[1] / "firmware/xiaozhi_tutor/server/tutorFlow.py"
        spec = importlib.util.spec_from_file_location("review_display", path)
        flow = importlib.util.module_from_spec(spec)
        util = SimpleNamespace(audio_bytes_to_data_stream=lambda data, callback, **kw: callback(b"opus"))
        conn = SimpleNamespace(tts=SimpleNamespace(), sleep_pending=False, stop_event=asyncio.Event(),
                               session_id="session", sample_rate=16000, logger=MagicMock(),
                               websocket=SimpleNamespace(send=AsyncMock()))
        with patch.dict(sys.modules, {"core.handle.sendAudioHandle": MagicMock(),
                                      "core.providers.tts.dto.dto": MagicMock(), "core.utils.util": util}):
            spec.loader.exec_module(flow)
            flow._synthesize = AsyncMock(return_value=b"audio")
            flow.sendAudioMessage = AsyncMock()
            self.assertTrue(await flow._speak(conn, "开始复习。请读这个词。", "坪坝", split_feedback=True))
        frames = [json.loads(c.args[0]) for c in conn.websocket.send.await_args_list]
        self.assertEqual([f["type"] for f in frames], ["stt","tts"])
        self.assertEqual(frames[0]["text"], "")
        self.assertTrue(frames[1]["tutor_playback"])
        self.assertEqual(flow.sendAudioMessage.await_args_list[0].args[-1], "坪坝")

    def test_single_reading_context_and_tone(self):
        import xiaoban_service as tutor
        items = tutor.READING_ITEMS["L01-P1-M1-Q1"]
        for text in ("爸。", "嗯，坝", "这个字读爸。", "我读的是，坝。", "爸，爸。", "bà"):
            self.assertEqual(tutor.judge_reading(items,text), "good", text)
        for text in ("对", "对的。", "。", "嗯", "ba", "这是选项吗"):
            self.assertEqual(tutor.judge_reading(items,text), "unclear", text)
        self.assertEqual(tutor.judge_reading(items,"八"), "weak")
        self.assertNotIn("坪坝",tutor.reading_retry_prompt(tutor.READING_ITEMS["L01-P1-M1-Q4"]))

    async def test_prompt_once_per_question(self):
        path = Path(__file__).resolve().parents[1] / "firmware/xiaozhi_tutor/server/tutorFlow.py"
        spec = importlib.util.spec_from_file_location("review_display", path)
        flow = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"core.handle.sendAudioHandle": MagicMock(),
                                      "core.providers.tts.dto.dto": MagicMock()}):
            spec.loader.exec_module(flow)
        conn = SimpleNamespace(tutor_stage="review", tutor_answer_mode="reading", tutor_qid="q1")
        play, key = flow._prepare_prompt(conn, "请再读一次。", "坝")
        self.assertTrue(play and conn.single_reading)
        conn.retry_spoken_for = key
        self.assertFalse(flow._prepare_prompt(conn, "请再读一次。", "坝")[0])
        for text in ("。", "对的。", "那个这是不是个选项啊？"):
            self.assertTrue(await flow.tutor_handle(conn, text))
        flow._knowledge_handle = AsyncMock(return_value=True)
        await flow.tutor_handle(conn, "爸。")
        flow._knowledge_handle.assert_awaited_once_with(conn,"爸。")
        conn.tutor_qid = "q2"
        self.assertTrue(flow._prepare_prompt(conn, "请按顺序再读一遍框里的字。", "坪坝\n洁白")[0])
        self.assertFalse(conn.single_reading)

import asyncio
import importlib.util
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from test_paths import voice_module
import xiaoban_service as service


def load_flow():
    spec = importlib.util.spec_from_file_location("intent_flow", voice_module("tutorFlow.py"))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "core.handle.sendAudioHandle": SimpleNamespace(sendAudioMessage=AsyncMock()),
        "core.providers.tts.dto.dto": SimpleNamespace(SentenceType=object()),
    }):
        spec.loader.exec_module(module)
    return module


class Intent(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.f = load_flow()
        self.f._knowledge_handle = AsyncMock(return_value=True)
        self.f._speak = AsyncMock()
        self.c = SimpleNamespace(single_reading=True, tutor_stage="review", close=AsyncMock())

    async def test_exit_before_filters(self):
        for stage in ["review", "confirm", None]:
            self.c.tutor_stage = stage
            self.c.daily_offer = None if stage else ("course:x", 100)
            for phrase in ["结束复习。","停止复习","取消复习","小伴请先暂停这次复习吧","我不想继续复习了"]:
                self.assertTrue(await self.f.tutor_handle(self.c,phrase))
                self.f._knowledge_handle.assert_awaited_with(self.c,"结束复习")

    async def test_decline(self):
        self.c.tutor_stage = "confirm"
        for phrase in ["不要","算了","不复习","不开始","下次再说吧"]:
            self.assertIn(await self.f._review_intent(self.c,phrase), ("STOP","DECLINE"))
        self.c.restart_offer = ("course:x", 100)
        self.assertEqual(await self.f._review_intent(self.c,"取消"), "DECLINE")
        self.assertEqual(await self.f._review_intent(self.c,"停止复习"), "STOP")

    async def test_semantic(self):
        model = Mock(return_value="HELP")
        self.c.llm = SimpleNamespace(response_no_stream=model)
        await self.f.tutor_handle(self.c,"我连第一步都没摸着门道")
        self.f._knowledge_handle.assert_awaited_with(self.c,"我不会")
        model.return_value="STOP"
        self.assertEqual(await self.f._review_intent(self.c,"今天就学到这里行吗"),"STOP")
        for phrase in ["不要停止复习","不要提示","下一题","二百三十八元"]:
            self.assertFalse(await self.f._review_intent(self.c,phrase))
        model.side_effect=TimeoutError
        self.assertFalse(await self.f._review_intent(self.c,"我不会忘记这一天"))
        self.c.tutor_stage=None
        self.assertFalse(await self.f._review_intent(self.c,"停止复习"))

    async def test_active_pause_before_pending_answer(self):
        spec = importlib.util.spec_from_file_location("intent_kg",voice_module("knowledgeVoice.py"))
        kg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(kg)
        kg.device_token = Mock(return_value="test")
        kg.request = Mock(return_value={})
        kg._badge = AsyncMock()
        self.c.kg_active = True
        self.c.kg_sid = "course-unit"
        self.c.kg_pending = {"text":"pending"}
        self.f._knowledge_handle = lambda c,t: kg.handle(c,t,self.f)
        with patch.dict("os.environ",XIAOBAN_KG_BINDINGS="test"):
            await self.f.tutor_handle(self.c,"停止复习")
        kg.request.assert_called_once_with("test","/pause",{"session_id":"course-unit"})
        self.assertIsNone(self.c.kg_pending)
        self.assertIsNone(self.c.tutor_stage)

    async def test_debug_stop(self):
        self.c.tutor_stage="debug"
        self.c.tutor_debug_id="one"
        self.f._debug_action=AsyncMock()
        await self.f.tutor_handle(self.c,"结束复习")
        self.f._debug_action.assert_awaited_once_with(self.c,"one","cancel")
        self.c.close.assert_awaited_once()


class Help(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        service.load_kb()
        cls.q=service._qindex["MA6X-02-Q04"]

    def test_actual_math(self):
        for text in ["我不会。","我不会做，你给我讲讲。"]:
            state={"attempt":0}
            out=service.debug_answer(self.q,state,text)
            self.assertIn("238",out["say"])
            self.assertFalse(out["done"])
            self.assertNotIn("verdict",out)
            self.assertEqual(state["attempt"],0)
            with patch.object(service.rubric_eval,"request_decision",return_value={"outcome":"good"}):
                self.assertEqual(service.debug_answer(self.q,state,"238元")["verdict"],"assisted")

    def test_generated(self):
        q=dict(self.q,explanation="")
        state={"attempt":0}
        with patch.object(service.rubric_eval,"request_decision",return_value={"explanation":"原价乘折扣，得到238元。"}) as model:
            for _ in range(2):
                self.assertIn("原价乘折扣",service.debug_answer(q,state,"我不会")["say"])
            model.assert_called_once()
        with patch.object(service.rubric_eval,"request_decision",side_effect=TimeoutError):
            self.assertIn("238",service.speech_explanation(q))

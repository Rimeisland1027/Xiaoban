"""Turn timing and probe races independent of the device or installed ASR model."""
import asyncio
import importlib.util
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import xiaoban_service as tutor
from test_paths import voice_module


def load(name):
    spec=importlib.util.spec_from_file_location(name,voice_module(name+'.py'))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check=load('completeness')


def load_base():
    fake={name: MagicMock() for name in (
        'config.logger','core.providers.asr.dto.dto','core.handle.receiveAudioHandle',
        'core.handle.reportHandle','core.utils.util','core.utils.voiceprint_provider')}
    fake['core.providers.asr.completeness']=check
    with patch.dict(sys.modules,fake):
        return load('asr_base')


class FastTurns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tutor.load_kb()

    def policy(self,key):
        q=tutor._qindex[key]
        return tutor.question_policy(q,tutor.reading_items(q))

    @staticmethod
    def end(p,text):
        return check.silence_deadline(p,*check.turn_complete(text,p))

    def test_hesitations_remain_open(self):
        p=self.policy('YW6X-L03-C5')
        for t in ('嗯。','因为，','我觉得。','对故乡的思念，还有。','我再想想','不对。','我改成','让我想一想'):
            self.assertGreaterEqual(self.end(p,t),3500,t)
        self.assertLessEqual(self.end(p,'对故乡的思念之情。'),1200)
        for t in ('这题待会儿再做','下一题','我不会','退出复习','从头开始','我说完了'):
            self.assertEqual(self.end(p,t),p['check'],t)
        self.assertFalse(check.strip_command('我不会',p)[1])
        self.assertEqual(check.strip_command('这是答案。我说完了。',p),('这是答案',True))

    def test_reciting_is_not_single_clause(self):
        q=tutor._qindex['YW6X-L03-B1']
        p=tutor.debug_answer(q,{},'我不会')['listen_policy']
        self.assertGreaterEqual(self.end(p,'春城无处不飞花，'),3000)
        self.assertGreaterEqual(self.end(p,'春城无处不飞花。'),3000)
        self.assertLessEqual(self.end(p,'春城无处不飞花，寒食东风御柳斜。'),850)
        self.assertGreaterEqual(self.end(self.policy('YW6X-L03-B1'),'春城无处不飞花，寒食东风御柳斜。'),4500)

    def test_negative_answer_before_an_explanation(self):
        p = self.policy('YW3S-V2-C091')
        for text in ('不会，', '不会。', '不会……', '我不会，'):
            self.assertGreaterEqual(self.end(p, text), p['quiet'], text)
        self.assertEqual(self.end(p, '我不会。'), p['check'])
        self.assertLess(self.end(p, tutor._qindex['YW3S-V2-C091']['answer']), p['quiet'])

    def test_wait_for_points_and_reason(self):
        p=self.policy('YW6X-L05-C1')
        for t in ('流落荒岛，发现野人脚印','一号，二号，不对，三号，四号','一号，二号，二号，三号'):
            self.assertGreaterEqual(self.end(p,t),4500)
        self.assertLessEqual(self.end(p,'流落荒岛，发现野人脚印，救下星期五，回到英国'),1300)
        p=self.policy('YW6X-L03-C3')
        self.assertGreaterEqual(self.end(p,'寒食节和中秋节'),3500)
        self.assertLessEqual(self.end(p,'寒食节和中秋节，还有七夕节。'),1200)
        p=self.policy('YW6X-L03-C6')
        self.assertGreaterEqual(self.end(p,'春风又绿江南岸，明月何时照我还。'),2500)
        self.assertGreaterEqual(self.end(p,'依据是。'),2500)

    def test_word_and_number_boundaries(self):
        p=self.policy('YW6X-L03-R1')
        self.assertGreaterEqual(self.end(p,'迢迢。'),2500)
        self.assertLessEqual(self.end(p,'迢迢，擢素手。'),700)
        p=tutor.question_policy(dict(stem='计算',_subject='数学'))
        self.assertGreaterEqual(self.end(p,'三点'),2300)
        self.assertLessEqual(self.end(p,'三点五'),900)
        p=tutor.question_policy(dict(stem='口答',_subject='英语'))
        self.assertGreaterEqual(self.end(p,'I went to'),6000)
        self.assertGreaterEqual(self.end(p,'I have a'),6000)
        self.assertGreaterEqual(self.end(p,'I love blue.'),2000)

    def test_all_questions_keep_first_and_limit(self):
        for q in tutor._qindex.values():
            p=tutor.question_policy(q,tutor.reading_items(q))
            self.assertTrue(0<p['check']<=p['quiet']<p['first']<p['limit'])
            self.assertLessEqual(p['check']+p['grace'],p['quiet']+p['extra'])


class ProbeRace(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.base=load_base()
        class Probe(self.base.ASRProviderBase):
            async def speech_to_text(self,*args,**kwargs):
                raise AssertionError('unexpected live recognizer')
        self.asr=Probe()
        self.asr.speech_to_text_wrapper=AsyncMock(return_value=('我不会。',None))
        p=tutor.question_policy(dict(stem='说一说',_subject='语文'))
        self.c=NS(vad_probe_epoch=8,turn_cached=None,turn_deadline=0,session_id='test',
                  vad_probe_pending=True,listen_policy=p,vad_silence_samples=10000)

    async def test_stale_before_lock(self):
        async with self.asr._turn_lock():
            probe=asyncio.create_task(self.asr._probe_turn_end(self.c,bytes(48000),8))
            await asyncio.sleep(0)
            self.c.vad_probe_epoch=9
        await probe
        self.asr.speech_to_text_wrapper.assert_not_awaited()
        self.assertFalse(self.c.turn_cached)
        self.assertTrue(self.c.vad_probe_pending)

    async def test_stale_after_asr(self):
        async def resumed(*args,**kwargs):
            self.c.vad_probe_epoch+=1
            return '我不会',None
        self.asr.speech_to_text_wrapper=AsyncMock(side_effect=resumed)
        await self.asr._probe_turn_end(self.c,bytes(48000),8)
        self.assertFalse(self.c.turn_cached)
        self.assertEqual(self.c.turn_deadline,0)

    async def test_cache_uses_audio_snapshot(self):
        await self.asr._probe_turn_end(self.c,bytes(48000),8)
        self.assertEqual(self.c.turn_cached[:3],(48000,'我不会。',8))
        self.assertEqual(self.c.turn_deadline,self.c.listen_policy['check'])
        self.assertFalse(self.c.vad_probe_pending)
        self.assertLess(len(self.asr.speech_to_text_wrapper.await_args.args[0][0]),48000)

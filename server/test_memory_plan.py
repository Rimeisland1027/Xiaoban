import asyncio
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch
import test_knowledge_identity as base
import publish_g6x_curriculum as catalogue
import xiaoban_service as tutor
from test_paths import first_existing, source_file, voice_dir, voice_module


class MemoryTest(TestCase):
    def setUp(self):
        a=self.api=base.IdentityTests()
        a.setUp()
        self.addCleanup(a.doCleanups)
        self.student=a.student(a.guardian,'小雨')
        catalogue.publish_all(a.db)
        self.enterContext(patch.object(tutor,'CARD_DIR',str(a.db.parent/'cards')))
        self.clock=self.enterContext(patch('knowledge_identity.now_ms',return_value=1800000000000))
        self.path='/students/'+self.student+'/memory'

    def seed(self,grade):
        a=self.api
        data=dict(run_id=grade,qid='YW6X-L01-R1')
        self.assertEqual(a.call('/device/single-start',a.device,data)[0],200)
        self.assertEqual(a.call('/device/single-answer',a.device,dict(run_id=grade,text='测试',verdict=grade))[0],200)

    def test_daily(self):
        a=self.api
        self.assertEqual(a.call(self.path,a.other)[0],404)
        self.assertFalse(a.call(self.path,a.guardian)[1]['items'])
        self.seed('wrong')
        self.assertEqual(a.call(self.path,a.guardian)[1]['due_count'],0)
        self.clock.return_value+=600000
        plan=a.call(self.path,a.guardian)[1]
        self.assertEqual(plan['queue'],['YW6X-L01-R2'])
        def daily(action):
            return a.call('/device/daily',a.device,dict(action=action))[1]
        self.assertIn('复习',daily('preview')['say'])
        self.assertFalse(a.call('/device/session',a.device)[1]['session'])
        first=daily('start')
        self.assertEqual(first['attempt_id'],daily('start')['attempt_id'])
        payload={key:first[key] for key in ('session_id','attempt_id','qid')}
        payload['text']='小贩 恰好'
        ans=a.call('/device/answer',a.device,payload)[1]
        self.assertTrue(ans['done'])
        self.assertEqual(ans,a.call('/device/answer',a.device,payload)[1])
        plan=a.call(self.path,a.guardian)[1]
        self.assertEqual(plan['history'][0]['good'],1)
        self.assertEqual(a.call(self.path+'?book=g6x',a.guardian)[1]['history'],plan['history'])
        self.assertEqual(a.call(self.path+'?book=g3s',a.guardian)[1]['history'],[])
        self.assertFalse(plan['queue'])
        self.assertGreater(plan['items'][0]['due'],self.clock.return_value)

    def test_resume_offer(self):
        a = self.api
        a.select(self.student)
        selected = a.call('/device/selection',a.device)[1]['selection_id']
        self.assertEqual(a.call('/device/start',a.device,dict(selection_id=selected))[0],200)
        preview = a.call('/device/daily',a.device,dict(action='preview'))[1]
        self.assertTrue(preview['resume'])
        self.assertEqual(a.call('/device/daily',a.device,dict(action='start',offer=preview['offer']))[1]['session_id'],selected)
        self.assertEqual(a.call('/device/cancel',a.device,dict(session_id=selected))[0],200)
        self.assertNotIn('session_id',a.call('/device/daily',a.device,dict(action='start',offer=preview['offer']))[1])

    def test_scope(self):
        self.seed('assisted')
        a=self.api
        self.assertEqual(a.call(self.path,a.guardian)[1]['items'][0]['due'],self.clock.return_value+86400000)
        second=a.student(a.guardian,'小明')
        self.assertFalse(a.call('/students/'+second+'/memory',a.guardian)[1]['items'])
        self.assertIn('选择',a.call('/device/daily',a.device,{'action':'start'})[1]['say'])

    def test_voice(self):
        self.seed('wrong')
        self.clock.return_value+=601000
        a=self.api
        path=voice_module("knowledgeVoice.py")
        spec=importlib.util.spec_from_file_location('daily_voice',path)
        voice=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(voice)
        voice.BASE=a.url+'/device'
        voice.device_token=lambda *args:a.device['token']
        flow=SimpleNamespace(re=__import__('re'),TUTOR_WORDS=[],WAKE_WORDS=[],_speak=AsyncMock(),_speak_review_start=AsyncMock())
        conn=SimpleNamespace(close=AsyncMock())
        async def run():
            for phrase in ('今天我要复习什么？','开始今日复习','小贩 恰好'):
                self.assertTrue(await voice.handle(conn,phrase,flow))
        with patch.dict(os.environ,XIAOBAN_KG_BINDINGS='test'):
            asyncio.run(run())
        conn.close.assert_awaited_once()
        self.assertEqual(a.call(self.path,a.guardian)[1]['history'][0]['good'],1)

    def test_wake_offer(self):
        a = self.api
        path = voice_module("knowledgeVoice.py")
        spec = importlib.util.spec_from_file_location('invite_voice',path)
        voice = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(voice)
        voice.BASE = a.url+'/device'
        voice.device_token = lambda *args:a.device['token']
        flow = SimpleNamespace(re=__import__('re'), TUTOR_WORDS=['开始复习'], WAKE_WORDS=['小伴'],
                               _speak=AsyncMock(return_value=True), _speak_review_start=AsyncMock())
        conn = SimpleNamespace(tts=True, close=AsyncMock(), websocket=AsyncMock())
        async def run():
            async def say(text):
                return await voice.handle(conn,text,flow)
            self.assertFalse(await say('小伴'))
            self.seed('wrong')
            self.clock.return_value += 601000
            for reply, handled in [('等会儿',True),('讲故事',False)]:
                self.assertTrue(await say('小伴'))
                self.assertEqual(await say(reply),handled)
                self.assertFalse(await say('小伴'))
                voice._remind_after.clear()
            self.assertTrue(await say('小伴'))
            conn.daily_offer = ('obsolete',conn.daily_offer[1])
            self.assertTrue(await say('好的'))
            self.assertFalse(a.call('/device/session',a.device)[1]['session'])
            voice._remind_after.clear()
            self.assertTrue(await say('小伴'))
            self.assertTrue(await say('好呀！'))
            self.assertEqual(conn.tutor_stage,'review')
            self.assertTrue(await say('小贩 恰好'))
            self.assertIn('独立答对1题', flow._speak.await_args.args[1])
            events = str(conn.websocket.send.await_args_list)
            for badge in ('待复习 1 项','今日复习 1/1','本轮完成'):
                self.assertIn(badge,events)
        with patch.dict(os.environ,XIAOBAN_KG_BINDINGS='test'):
            asyncio.run(run())


    def test_skip_preserves_due_and_selection(self):
        a=self.api
        self.seed('partial')
        self.clock.return_value+=601000
        a.select(self.student,lesson_id='YW6X-FULL-L01')
        pending=a.call('/device/selection',a.device)[1]
        current=a.call('/device/daily',a.device,dict(action='start'))[1]
        fields={k:current[k] for k in ('session_id','qid','attempt_id')}
        _,reply=a.call('/device/answer',a.device,dict(fields,text='下一题'))
        self.assertTrue(reply['done'])
        self.assertEqual(a.call(self.path,a.guardian)[1]['due_count'],1)
        self.assertEqual(a.call('/device/selection',a.device)[1],pending)

    def test_daily_stays_in_selected_book(self):
        a=self.api
        self.seed('wrong')
        self.clock.return_value+=601000
        self.assertEqual(a.call(self.path+'?book=g6x',a.guardian)[1]['queue'],['YW6X-L01-R2'])
        self.assertEqual(a.call(self.path+'?book=g3s',a.guardian)[1]['items'],[])
        self.assertEqual(a.call(self.path+'?book=g9x',a.guardian)[0],400)
        a.select(self.student)
        out=a.call('/device/daily',a.device,dict(action='start'))[1]
        self.assertNotIn('session_id',out)
        a.select(self.student,lesson_id='YW6X-FULL-L01')
        self.assertEqual(a.call('/device/daily',a.device,dict(action='start'))[1]['qid'],'YW6X-L01-R2')

    def test_switch_student_blocks_old_daily_and_preserves_progress(self):
        a = self.api
        self.seed('wrong')
        self.clock.return_value += 601000
        other = a.student(a.guardian, '同学')
        def choose(student):
            self.assertEqual(a.select(student, lesson_id='YW6X-FULL-L01')[0], 201)
        def daily(action, **kw):
            code, data = a.call('/device/daily', a.device, dict(action=action, **kw))
            self.assertEqual(code, 200)
            return data
        choose(self.student)
        first = daily('start')
        old_offer = daily('preview')['offer']
        choose(other)
        self.assertIsNone(a.call('/device/session', a.device)[1]['session'])
        self.assertNotIn('offer', daily('preview'))
        self.assertNotIn('session_id', daily('start', offer=old_offer))
        self.assertNotIn('session_id', daily('start'))
        self.assertEqual(a.call('/device/question', a.device, {'session_id': first['session_id']})[0], 409)
        old = {key: first[key] for key in ('session_id','attempt_id','qid')}
        self.assertEqual(a.call('/device/answer', a.device, dict(old, text='小贩 恰好'))[0], 409)
        self.assertEqual(a.call('/students/'+other+'/memory', a.guardian)[1]['items'], [])
        self.assertEqual(a.call(self.path, a.guardian)[1]['history'], [])
        choose(self.student)
        self.assertEqual(daily('start')['attempt_id'], first['attempt_id'])

    def test_student_switch_rejects_delayed_single_answer(self):
        a = self.api
        other = a.student(a.guardian, '同学')
        a.select(self.student, lesson_id='YW6X-FULL-L01')
        start = dict(run_id='delayed', qid='YW6X-L01-R1')
        result = dict(run_id='delayed', text='错', verdict='wrong')
        self.assertEqual(a.call('/device/single-start', a.device, start)[0], 200)
        a.select(other, lesson_id='YW6X-FULL-L01')
        self.assertEqual(a.call('/device/single-start', a.device, start)[0], 409)
        self.assertEqual(a.call('/device/single-answer', a.device, result)[0], 409)
        self.assertEqual(a.call(self.path, a.guardian)[1]['items'], [])
        self.assertEqual(a.call('/students/'+other+'/memory', a.guardian)[1]['items'], [])

    def test_independent_recall(self):
        self.seed('good')
        a=self.api
        first=a.call(self.path,a.guardian)[1]['items'][0]
        self.clock.return_value=first['due']+86400000
        after=a.call(self.path,a.guardian)[1]['items'][0]
        self.assertLess(after['recall'],first['recall'])
        self.assertEqual(after['due'],first['due'])

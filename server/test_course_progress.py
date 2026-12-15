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


class Progress(TestCase):
    def setUp(self):
        a=self.a=base.IdentityTests()
        a.setUp()
        self.addCleanup(a.doCleanups)
        self.student=a.student(a.guardian,'学生')
        catalogue.publish_all(a.db)
        self.enterContext(patch.object(tutor,'CARD_DIR',str(a.db.parent/'cards')))
        self.time=self.enterContext(patch('knowledge_identity.now_ms',return_value=1800000000000))
        self.pick=self.enterContext(patch('course_plan.local_selection',return_value=(('YW6X-FULL-L05',1),None)))

    def call(self,path,**data):
        code,out=self.a.call('/device/'+path,self.a.device,data)
        self.assertEqual(code,200,out)
        return out

    def start(self,mode='mixed'):
        return self.call('course',mode=mode)

    def answer(self,q,text='下一题'):
        return self.call('answer',text=text,**{k:q[k] for k in ('qid','session_id','attempt_id')})

    def test_exit_restart_switch_complete(self):
        first=self.start()
        second=self.answer(first)
        self.assertEqual(self.answer(first),second)
        self.assertEqual(self.start()['attempt_id'],second['attempt_id'])
        self.call('pause',session_id=second['session_id'])
        self.assertEqual(self.start()['qid'],second['qid'])
        self.pick.return_value=(('YW-G3S-U1-L01',1),None)
        other=self.start()
        self.assertNotEqual(other['session_id'],second['session_id'])
        self.pick.return_value=(('YW6X-FULL-L05',1),None)
        q=self.start()
        self.assertEqual(q['attempt_id'],second['attempt_id'])
        while not q.get('done'):
            q=self.answer(q)
        self.assertEqual(self.start()['say'],'今日复习已经完成啦！')
        self.time.return_value+=86400000
        self.assertEqual(self.start()['qid'],first['qid'])

    def test_mix_and_errors(self):
        data=dict(run_id='wrong',qid='YW6X-L01-R1')
        self.call('single-start',**data)
        self.call('single-answer',run_id='wrong',text='错',verdict='wrong')
        self.assertEqual(self.start('preview')['due'],0)
        self.time.return_value+=600001
        self.assertEqual(self.start('preview')['due'],1)
        q=self.start()
        self.assertEqual(q['qid'],data['qid'])
        new=self.start('new')
        self.assertNotEqual(new['qid'],q['qid'])
        self.assertEqual(self.start('wrong')['qid'],data['qid'])
        self.assertEqual(self.start()['qid'],new['qid'])

    def test_offer_change_and_retry(self):
        old = self.start('preview')
        self.pick.return_value=(('YW-G3S-U1-L01',1),None)
        changed = self.call('course',mode='mixed',offer=old['offer'])
        self.assertNotIn('session_id',changed)
        self.assertFalse(self.a.call('/device/session',self.a.device)[1]['session'])
        q=self.start()
        with patch.object(tutor,'debug_answer',return_value=dict(done=True,verdict='unscorable',say='没听清')):
            retry=self.answer(q,'测试')
        self.assertEqual(q['qid'],retry['qid'])
        self.assertEqual(self.start()['attempt_id'],retry['attempt_id'])

    def test_pause_daily(self):
        self.call('single-start',run_id='bad',qid='YW6X-L01-R1')
        self.call('single-answer',run_id='bad',text='错',verdict='wrong')
        self.time.return_value+=600001
        q=self.call('daily',action='start')
        self.call('pause',session_id=q['session_id'])
        self.assertEqual(self.call('daily',action='start')['attempt_id'],q['attempt_id'])

    def test_web_book_change_protects_active_and_paused_daily(self):
        self.call('single-start',run_id='bad',qid='YW6X-L01-R1')
        self.call('single-answer',run_id='bad',text='错',verdict='wrong')
        self.time.return_value += 600001
        first = self.call('daily', action='start')
        offer = self.call('daily', action='preview')['offer']
        six = self.pick.return_value
        self.pick.return_value = (('YW-G3S-U1-L01',1),None)
        self.assertIsNone(self.a.call('/device/session',self.a.device)[1]['session'])
        self.assertNotIn('offer', self.call('daily', action='preview'))
        self.assertNotIn('session_id', self.call('daily', action='start', offer=offer))
        old = {k:first[k] for k in ('session_id','qid','attempt_id')}
        self.assertEqual(self.a.call('/device/answer',self.a.device,dict(old,text='小贩 恰好'))[0],409)
        self.assertEqual(self.a.call('/device/question',self.a.device,dict(session_id=first['session_id']))[0],409)
        self.call('pause',session_id=first['session_id'])
        self.assertNotIn('session_id', self.call('daily',action='start'))
        self.assertNotIn('offer', self.call('daily',action='preview'))
        self.pick.return_value = six
        self.assertEqual(self.call('daily',action='start')['attempt_id'],first['attempt_id'])

    def test_consolidate(self):
        first=self.start()
        with patch.object(tutor,'debug_answer',return_value=dict(done=True,verdict='wrong',say='再练。')):
            q=self.answer(first,'错')
            self.assertEqual(q['total'],first['total']+1)
        while q['qid']!=first['qid']:
            q=self.answer(q)
        with patch.object(tutor,'debug_answer',return_value=dict(done=True,verdict='wrong',say='再练。')):
            self.assertTrue(self.answer(q,'错')['done'])

    def test_voice_reconnect(self):
        path=voice_module("knowledgeVoice.py")
        spec=importlib.util.spec_from_file_location('course_voice',path)
        voice=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(voice)
        voice.BASE=self.a.url+'/device'
        voice.device_token=lambda *args:self.a.device['token']
        flow=SimpleNamespace(re=__import__('re'),TUTOR_WORDS=['开始复习'],WAKE_WORDS=['小伴'],_speak=AsyncMock())
        async def run():
            conn=SimpleNamespace()
            for phrase in ('开始复习','跳过旧题，直接复习新课','跳过'):
                self.assertTrue(await voice.handle(conn,phrase,flow))
            expected=conn.kg_turn
            self.assertTrue(await voice.handle(conn,'退出复习',flow))
            for i in range(2):
                conn=SimpleNamespace()
                self.assertTrue(await voice.handle(conn,'开始复习',flow))
                self.assertEqual(expected,conn.kg_turn)
        with patch.dict(os.environ,XIAOBAN_KG_BINDINGS='test'):
            asyncio.run(run())

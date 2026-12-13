import asyncio,importlib.util,os,re,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock,patch
import test_course_progress as prog
import knowledge_store as store

class Boundary(unittest.TestCase):
    def setUp(self):
        c=self.c=prog.Progress()
        c.setUp()
        self.addCleanup(c.doCleanups)
        c.pick.return_value=(('YW6X-FULL-L03',1),None)
        path=Path(__file__).resolve().parents[1]/'firmware/xiaozhi_tutor/server/knowledgeVoice.py'
        spec=importlib.util.spec_from_file_location('boundary_voice',path)
        v=self.voice=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(v)
        v.BASE=c.a.url+'/device'
        v.device_token=lambda *args:c.a.device['token']
        self.enterContext(patch.dict(os.environ,XIAOBAN_KG_BINDINGS='test'))
        self.flow=SimpleNamespace(re=re,TUTOR_WORDS=['开始复习'],WAKE_WORDS=['小伴'],_speak=AsyncMock(return_value=True))
        self.conn=SimpleNamespace(tts=True)

    async def say(self,t,handled=True):
        self.assertEqual(await self.voice.handle(self.conn,t,self.flow),handled,t)
        return self.flow._speak.await_args.args[1] if self.flow._speak.await_args else ''

    def test_exact_dialogue(self):
        c=self.c
        first=q=c.start()
        with patch.object(prog.tutor,'debug_answer',return_value=dict(done=True,verdict='wrong',say='再练。')):
            for _ in range(5):q=c.answer(q,'错')
        for _ in range(10):q=c.answer(q)
        with store.connect(c.a.db) as db:
            before=db.execute('SELECT count(*) FROM kg_review_record').fetchone()[0]
            self.assertGreater(before,0)
        c.call('pause',session_id=q['session_id'])
        async def run():
            self.assertIn('第16题',await self.say('小伴'))
            self.assertIn('第一题',await self.say('从头开始。'))
            self.assertIn('保留',await self.say('取消'))
            self.assertIn('第16题',c.start('preview')['say'])
            await self.say('继续复习')
            self.assertEqual(q['attempt_id'],self.conn.kg_turn)
            self.assertIn('第一题',await self.say('从头开始复习'))
            await self.say('确认重来')
            self.assertEqual(self.conn.tutor_qid,first['qid'])
            self.assertNotEqual(self.conn.kg_sid,first['session_id'])
            self.assertEqual(c.start()['attempt_id'],self.conn.kg_turn)
            with store.connect(c.a.db) as db:
                self.assertEqual(before,db.execute('SELECT count(*) FROM kg_review_record').fetchone()[0])
        asyncio.run(run())

    def test_boundary(self):
        async def run():
            await self.say('从头开始',False)
            await self.say('小伴')
            self.assertIn('继续',await self.say('怎么练'))
            await self.say('讲故事',False)
            self.conn.daily_offer=('course:old',time.monotonic()-1)
            self.assertIn('过期',await self.say('从头开始'))
            await self.say('重新开始复习')
            self.c.pick.return_value=(('YW6X-FULL-L05',1),None)
            self.assertIn('选课变了',await self.say('确认重来'))
            self.assertFalse(self.c.a.call('/device/session',self.c.a.device)[1]['session'])
        asyncio.run(run())

    def test_stale_turn(self):
        c=self.c
        q=c.start()
        token=c.call('course',mode='restart_check')['offer']
        nxt=c.answer(q)
        self.assertNotIn('session_id',c.call('course',mode='restart',offer=token))
        self.assertEqual(c.start()['attempt_id'],nxt['attempt_id'])

    def test_invite_restart(self):
        c=self.c
        first=c.start()
        old=c.answer(first)
        async def run():
            await self.say('小伴')
            self.assertIn('确认重来',await self.say('从头开始。'))
            await self.say('嗯')
            self.assertEqual(old['attempt_id'],c.start()['attempt_id'])
            await self.say('确认重来')
            self.assertEqual(self.conn.tutor_qid,first['qid'])
            self.assertNotEqual(self.conn.kg_sid,old['session_id'])
            self.assertEqual(self.conn.tutor_stage,'review')
        asyncio.run(run())

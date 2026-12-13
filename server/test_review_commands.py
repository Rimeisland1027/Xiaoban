import unittest
from unittest.mock import patch
import test_course_progress as prog
import xiaoban_service as s
import knowledge_store as store
from review_commands import command

class Commands(unittest.TestCase):
    def setUp(self):
        self.c=prog.Progress()
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)

    def test_later(self):
        c=self.c
        first=c.start()
        q=c.answer(first,'这题先跳过，待会儿再做。')
        self.assertEqual(c.answer(first,'这题先跳过，待会儿再做。'),q)
        self.assertNotEqual(q['qid'],first['qid'])
        self.assertEqual(q['index'],first['index'])
        c.call('pause',session_id=q['session_id'])
        q=c.start()
        for _ in range(first['total']-1):
            self.assertNotEqual(q['qid'],first['qid'])
            q=c.answer(q,'这题我已经会了')
        self.assertEqual(q['qid'],first['qid'])
        last=c.answer(q,'这题待会儿再做')
        self.assertIn('只剩',last['say'])
        done=c.answer(last,'这题先跳过')
        self.assertTrue(done['done'])
        self.assertIn(str(first['total'])+'题没计分',done['say'])
        with store.connect(c.a.db) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM kg_review_record').fetchone()[0],0)

    def test_help(self):
        c=self.c
        q=c.start()
        hint=c.answer(q,'这题我不会')
        self.assertNotIn('verdict',hint)
        q=c.answer(hint,'这题待会儿再做')
        for _ in range(q['total']-1):
            q=c.answer(q)
        self.assertIn(hint['say'],q['say'])
        with patch.object(s,'_graded_answer',return_value=dict(done=True,say='好',verdict='good')):
            self.assertEqual(c.answer(q,'试答')['verdict'],'assisted')

    def test_daily(self):
        c=self.c
        for i in (1,2):
            c.call('single-start',run_id=str(i),qid='YW6X-L0%d-R1'%i)
            c.call('single-answer',run_id=str(i),text='错',verdict='wrong')
        c.time.return_value+=600001
        first=c.call('daily',action='start')
        q=c.answer(first,'稍后再做')
        self.assertNotEqual(first['qid'],q['qid'])
        self.assertEqual(c.answer(q)['qid'],first['qid'])

    def test_wording(self):
        for t in ('这题先跳过','下一题','跳过这道题吧'):
            self.assertEqual(command(t),'skip')
        for t in ('他跳过了一条小河','我不会忘记这一天','我会了','我还没说完'):
            self.assertFalse(command(t))
        self.assertEqual(command('这题我已经会了。'),'known')
        self.assertEqual(command('这题待会儿再做'),'later')
        self.assertEqual(command('这题我不会'),'help')

    def test_legacy(self):
        c=self.c
        q=c.start()
        second=c.answer(q)
        session=dict(modules=[q['qid'],second['qid']],idx=0,qid=q['qid'],attempt=0)
        with patch.object(s,'get_session',return_value=session),patch.object(s,'put_session',side_effect=session.update),patch.object(s,'publish'):
            self.assertEqual(s.answer('这题待会儿再做')['qid'],second['qid'])
            self.assertEqual(session['modules'][-1],q['qid'])
            self.assertFalse(s.answer('这题我不会')['done'])
            self.assertTrue(session['followup'].startswith(('guide:','poem:')))

    def test_poem_defer(self):
        c=self.c
        c.pick.return_value=(('YW6X-FULL-L03',1),None)
        q=c.start()
        while q['qid']!='YW6X-L03-B1':
            q=c.answer(q)
        hint=c.answer(q,'这题我不会')
        line=c.answer(hint,'春城无处不飞花')
        nxt=c.answer(line,'这题待会儿再做')
        while nxt['qid']!=q['qid']:
            nxt=c.answer(nxt)
        self.assertEqual(nxt['display_text'],line['display_text'])
        self.assertEqual(c.answer(nxt,'这题我已经会了')['verdict'],'skipped')

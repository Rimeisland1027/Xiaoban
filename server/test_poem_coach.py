import sys,unittest,importlib.util
from pathlib import Path
from unittest.mock import patch
import xiaoban_service as s
import test_course_progress as prog
c=s.poem_coach
class Coach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s.load_kb()
        cls.q=s._qindex['YW6X-L03-B1']

    def test_bank(self):
        n=m=0
        for q in list(s._qindex.values()):
            if not c.supported(q):continue
            with self.subTest(q=q['qid']):
                verse=c.lines(q)
                state={}
                out=s.debug_answer(q,state,'我也不会被。')
                if not verse:
                    m+=1
                    self.assertEqual(out['verdict'],'skipped')
                    continue
                n+=1
                self.assertIn(verse[0],out['display_text'])
                for i in range(0,len(verse),2):
                    for line in verse[i:i+2]:
                        out=s.debug_answer(q,state,line)
                    if len(verse)<=2:break
                    self.assertIn('＿',out['display_text'])
                    out=s.debug_answer(q,state,''.join(verse[i:i+2]))
                self.assertEqual(state['poem']['stage'],'solo')
                self.assertEqual(out['display_text'],'请你背诵《'+q['stem'].split('《')[-1].split('》')[0]+'》。')
                out=s.debug_answer(q,state,''.join(verse))
                self.assertEqual(out['verdict'],'skipped' if q.get('_evaluation_mode')=='manual_audio' else 'assisted')
        self.assertEqual((n,m),(26,3))

    def test_whole_lines(self):
        q=s._qindex
        self.assertEqual(c.lines(q['YW6X-L03-B2'])[:2],['迢迢牵牛星，皎皎河汉女','纤纤擢素手，札札弄机杼'])
        self.assertEqual(c.lines(q['YW6X-L03-B1']),['春城无处不飞花，寒食东风御柳斜','日暮汉宫传蜡烛，轻烟散入五侯家'])
        self.assertEqual(c.lines(q['YW6X-GS-B8'])[1],'欲问行人去那边？眉眼盈盈处')
        self.assertEqual(c.lines(q['YW6X-GS-B9'])[1:3],['萧萧暮雨子规啼','谁道人生无再少？门前流水尚能西'])
        a={}
        out=s.debug_answer(q['YW6X-L03-B2'],a,'我不会')
        self.assertIn('跟我读，迢迢牵牛星，皎皎河汉女。',out['say'])
        self.assertTrue(out['display_text'].endswith('迢迢牵牛星，皎皎河汉女'))
        self.assertEqual(out['listen_policy']['chars'],10)
        # One recognizer slip (脉脉→默默 style) in a ten-character line still moves on.
        out=s.debug_answer(q['YW6X-L03-B2'],a,'迢迢牵牛星，皎皎河汗女')
        self.assertIn('纤纤擢素手，札札弄机杼',out['say'])
        s.debug_answer(q['YW6X-L03-B2'],a,'纤纤擢素手，札札弄机杼')
        self.assertEqual(a['poem']['stage'],'pair')
        out=s.debug_answer(q['YW6X-L03-B2'],a,'迢迢牵')
        self.assertEqual(a['poem']['stage'],'echo')

    def test_homophones_are_not_mistakes(self):
        g6=c.g6
        q=s._qindex['YW6X-L03-B2']
        whole=''.join(c.lines(q))
        heard=whole.replace('河汉女','河汗女').replace('脉脉','默默').replace('牵牛','千牛')
        self.assertEqual(g6.assess(q,heard).outcome,'good')
        self.assertEqual(g6.assess(q,whole.replace('河汉女','河山女')).outcome,'wrong')
        self.assertEqual(g6.assess(q,whole[:-1]).outcome,'wrong')
        self.assertTrue(g6.sound_eq('公鸡','攻击'))
        self.assertFalse(g6.sound_eq('公鸡','攻打'))
        a={}
        s.debug_answer(q,a,'我不会')
        s.debug_answer(q,a,'调调千牛星，皎皎河汗女')
        self.assertEqual(a['poem']['i'],1)
        # Split by a pause, then finished with homophones: still a full recitation.
        b={}
        s.debug_answer(q,b,heard[:10])
        self.assertEqual(s.debug_answer(q,b,heard[10:])['verdict'],'good')

    def test_help(self):
        a={}
        def ask(t):return s.debug_answer(self.q,a,t)
        v=c.lines(self.q)
        self.assertEqual(ask(''.join(v))['verdict'],'good')
        ask(v[0])
        self.assertIn(v[1],ask('我不会')['say'])
        self.assertIn(v[1],ask('等一下')['display_text'])
        self.assertIn(v[1],ask('再说一遍')['say'])
        ask('我也不会背')
        self.assertEqual(ask('我不会')['verdict'],'partial')
        a.clear()
        self.assertIn(v[0][:2],ask('给个提示')['say'])
        self.assertEqual(ask('下一题')['verdict'],'skipped')
        with patch.object(c.rubric_eval,'request_decision',return_value={'intent':'solo'}):
            self.assertEqual(c.intent('能不能让我试试'),'solo')

    def test_split_and_defer(self):
        q=self.q
        v=c.lines(q)
        a={}
        s.debug_answer(q,a,v[0])
        self.assertEqual(s.debug_answer(q,a,''.join(v[1:]))['verdict'],'good')
        a={}
        for t in ('我不会','我还是不会','我也不会被。'):
            out=s.debug_answer(q,a,t)
        self.assertEqual(out['verdict'],'partial')

    def test_probe(self):
        spec=importlib.util.spec_from_file_location('probe',Path(__file__).resolve().parents[1]/'firmware/xiaozhi_tutor/server/completeness.py')
        probe=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        p=s.question_payload(self.q)['listen_policy']
        for text in ('我不会。','我也不会被。','我也不会背。'):
            self.assertEqual(probe.turn_complete(text,p),(True,'submit'))

    def test_resume(self):
        case=prog.Progress()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.pick.return_value=(('YW6X-FULL-L03',1),None)
        q=case.start('new')
        for _ in range(60):
            if q['qid']==self.q['qid']:break
            q=case.answer(q)
        self.assertEqual(q['qid'],self.q['qid'])
        a=case.answer(q,'我不会')
        self.assertEqual(a,case.answer(q,'我不会'))
        v=c.lines(self.q)
        b=case.answer(a,v[0])
        case.call('pause',session_id=b['session_id'])
        resumed=case.start()
        self.assertEqual(resumed['attempt_id'],b['attempt_id'])
        self.assertIn(v[1],resumed['display_text'])
        result=case.answer(resumed,''.join(v))
        self.assertNotEqual(result['qid'],q['qid'])

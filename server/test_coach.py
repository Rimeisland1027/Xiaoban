import unittest, tempfile
from unittest.mock import patch
import xiaoban_service as t

class Coach(unittest.TestCase):
    def test_guided(self):
        t.load_kb()
        with tempfile.TemporaryDirectory() as cards, patch.object(t,'CARD_DIR',cards), patch.object(t,'DEBUG_DEVICE','test'), patch.object(t,'_debug_run',None):
            def play(run,answer):
                def send(action):
                    out,status=t.dispatch_debug_action('test',dict(id=run['id'],action=action,text=answer))
                    self.assertEqual(status,200)
                    return out
                prompt=send('claim')
                send('ready')
                grade=send('answer')
                send('finish')
                return prompt,grade,t.public_debug_run(t._debug_run)
            qid='YW6X-L01-R1'
            _,_,bad=play(t.queue_debug_question(qid),'大象 天空')
            self.assertIn('hint',bad)
            self.assertNotIn(qid,bad['siblings'])
            self.assertIsNone(t.queue_debug_question(qid,retry_of='stale'))
            self.assertIsNone(t.queue_debug_question(qid,record_learning=True,retry_of=bad['id']))
            prompt,grade,fixed=play(t.queue_debug_question(qid,retry_of=bad['id']),'眨眼 元宵')
            # 语音文本带读音标记，网页提示是去掉标记后的同一句。
            self.assertTrue(t.plain_say(prompt['say']).startswith(bad['hint']))
            self.assertEqual(grade['verdict'],'assisted')
            self.assertEqual(fixed['verdict'],'assisted')
            self.assertNotIn('hint',fixed)
            sibling=fixed['siblings'][0]
            self.assertEqual(sibling,'YW6X-L01-R2')
            _,_,last=play(t.queue_debug_question(sibling),'小贩 恰好')
            self.assertEqual(last['verdict'],'good')
            self.assertEqual(last['point'],fixed['point'])
            self.assertIn('脚印',t.coaching_hint(t._qindex['YW6X-L05-C1'],'救下星期五，发现脚印'))


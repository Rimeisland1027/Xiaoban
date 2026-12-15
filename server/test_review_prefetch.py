"""Voice hints use the stored order, never score an answer, and never publish a future card."""
import unittest
from unittest.mock import patch

import knowledge_review as review
import knowledge_store as store
import test_course_progress as course
import test_knowledge_review as formal


class PrefetchTests(unittest.TestCase):
    def fixture(self, cls=course.Progress):
        case = cls()
        case.setUp()
        self.addCleanup(case.doCleanups)
        return case

    def check_hint(self, before, after):
        self.assertEqual(before['prefetch'], dict(qid=after['qid'], say=after['spoken_stem'],
                         book=after['book'], answer_mode=after['answer_mode']))
        self.assertEqual(after['spoken_stem'], review.tutor.speech_stem(review.tutor._qindex[after['qid']]))

    def test_course_preview_restart_resume_and_replay(self):
        c = self.fixture()
        with patch.object(review.tutor, 'question_payload', side_effect=AssertionError('future card')):
            preview = c.start('preview')
        with store.connect(c.a.db) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM kg_review_cursor').fetchone()[0], 0)
        first = c.start()
        self.check_hint(preview, first)
        second = c.answer(first)
        self.check_hint(first, second)
        c.call('pause', session_id=first['session_id'])
        preview = c.start('preview')
        self.check_hint(preview, second)
        self.check_hint(c.start('restart_check'), first)
        self.assertEqual(c.start()['prefetch'], second['prefetch'])
        later = c.answer(second, '待会儿再做')
        self.check_hint(second, later)
        self.assertEqual(c.answer(first), second)
        self.assertEqual(c.answer(second, '待会儿再做'), later)
        current = later
        while current['index'] < current['total']:
            nxt = c.answer(current)
            self.check_hint(current, nxt)
            current = nxt
        self.assertEqual(current['qid'], second['qid'])
        self.assertNotIn('prefetch', current)
        done = c.answer(current)
        self.assertNotIn('spoken_stem', done)
        self.assertNotIn('prefetch', done)

    def test_warm_and_daily(self):
        c = self.fixture()
        for i in (1, 2):
            c.call('single-start', run_id=str(i), qid=f'YW6X-L0{i}-R1')
            c.call('single-answer', run_id=str(i), text='错', verdict='wrong')
        c.time.return_value += 600001
        warm = c.start('preview')
        self.assertGreater(warm['due'], 0)
        self.check_hint(warm, c.start())
        c.call('pause', session_id=c.start()['session_id'])
        preview = c.call('daily', action='preview')
        q = c.call('daily', action='start')
        self.check_hint(preview, q)
        self.check_hint(c.call('daily', action='preview'), q)
        c.call('pause', session_id=q['session_id'])
        again = c.call('daily', action='preview')
        self.check_hint(again, q)
        self.assertEqual(c.call('daily', action='start')['prefetch'], q['prefetch'])
        self.check_hint(q, c.answer(q))

    def test_regular_review_and_repeat(self):
        c = self.fixture(formal.FormalTests)
        first = c.prepare()
        _, retry = c.answer(first, '再说一遍')
        self.assertEqual(retry['prefetch'], first['prefetch'])
        self.assertEqual(retry['spoken_stem'], first['spoken_stem'])
        _, nxt = c.answer(retry, '坝')
        self.check_hint(first, nxt)

    def test_full_bank_matches_question_modes(self):
        t = review.tutor
        t.load_kb()
        with patch.object(t, 'card_bytes', return_value=('dummy', None)), \
                patch.object(t, 'english_figure_path', return_value=None), \
                patch.object(t, 'math_figure_path', return_value=None):
            for qid, q in t._qindex.items():
                after = dict(t.question_payload(q), spoken_stem=t.speech_stem(q))
                self.check_hint(review.prefetch({}, [qid]), after)

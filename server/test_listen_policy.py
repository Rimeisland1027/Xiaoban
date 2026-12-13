import unittest
from collections import Counter
import xiaoban_service as t
from listen_policy import question_policy, WINDOWS

class TestListenPolicy(unittest.TestCase):
    def test_bank(self):
        t.load_kb()
        policies={k:question_policy(q,t.reading_items(q)) for k,q in t._qindex.items()}
        self.assertGreaterEqual(len(policies),1385)
        self.assertEqual(set(WINDOWS),set(p['kind'] for p in policies.values()))
        for k,p in policies.items():
            self.assertTrue(0<p['check']<=p['quiet']<p['first']<p['limit'],k)
        q=t._qindex['YW6X-L05-C1']
        policy=t.question_payload(q)['listen_policy']
        self.assertEqual((policy['kind'],policy['points'],policy['quiet']),('sort',4,4500))
        self.assertNotIn('荒岛',str(policy))
        print(Counter(p['kind'] for p in policies.values()))

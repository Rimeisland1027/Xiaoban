"""G6X catalogues must publish and feed personal knowledge nodes after a formal answer."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import knowledge_graph as graph
import knowledge_review as review
import knowledge_store as store
import publish_g6x_curriculum as g6x
import test_knowledge_identity as base
from knowledge_catalog import validate
from knowledge_curriculum import load_periods


class G6XCurriculumTests(unittest.TestCase):
    def test_load_periods_includes_sixth_grade_demo_scope(self):
        periods = load_periods()
        self.assertEqual(len(periods[("MATH6X-01", 1)]), 14)
        self.assertIn("MA6X-01-Q01", periods[("MATH6X-01", 1)])
        self.assertIn("YW6X-L01-R1", periods[("YW6X-FULL-L01", 1)])
        self.assertIn("EN6X-U1-01-1", periods[("EN6X-FULL-U1", 1)])
        self.assertEqual(sum(len(qids) for qids in periods.values()
                             if qids and qids[0].startswith(("MA6X-", "YW6X-", "EN6X-"))), 541)

    def test_catalogues_cover_all_g6x_questions_and_publish_idempotently(self):
        periods = load_periods()
        releases = list(g6x.catalogues())
        self.assertEqual(len(releases), 43)
        self.assertEqual(sum(len(item["questions"]) for item in releases), 541)
        for release in releases:
            validate(release, periods)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "g6x.db"
            path.touch()
            store.migrate(path)
            first = g6x.publish_all(path)
            second = g6x.publish_all(path)
            self.assertEqual(first["questions"], 541)
            self.assertEqual(first["published"], 43)
            self.assertEqual(second["published"], 0)
            with store.connect(path) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM kg_point").fetchone()[0],
                                 first["points"])
                self.assertEqual(db.execute(
                    "SELECT count(DISTINCT qid) FROM kg_mapping").fetchone()[0], 541)

    def test_formal_g6x_answer_creates_star_map_node(self):
        identity = base.IdentityTests()
        identity.setUp()
        self.addCleanup(identity.doCleanups)
        review.tutor.CARD_DIR = str(identity.db.parent / "cards")
        review.tutor.load_kb()
        g6x.publish_all(identity.db)
        student = identity.student(identity.guardian, "六下星图")
        qid = "YW6X-L01-R1"
        status, started = identity.call(
            "/device/single-start", identity.device, {"run_id": "g6x-demo", "qid": qid})
        self.assertEqual((status, started), (200, {"recording": True}))
        answer = " ".join(item[0] for item in review.tutor.reading_items(review.tutor._qindex[qid]))
        status, result = identity.call(
            "/device/single-answer", identity.device, {"run_id": "g6x-demo", "text": answer})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["knowledge_status"], "mapped")
        with store.connect(identity.db) as db:
            payload = graph.graph(db, student, {})
        nodes = {node["kp_id"]: node for node in payload["nodes"] if node["node_type"] == "knowledge"}
        self.assertIn("yw6x.k001", nodes)
        self.assertEqual(nodes["yw6x.k001"]["subject"], "chinese")
        self.assertGreaterEqual(nodes["yw6x.k001"]["attempt_count"], 1)
        self.assertEqual(payload["stats"]["knowledge_count"], 1)


if __name__ == "__main__":
    unittest.main()

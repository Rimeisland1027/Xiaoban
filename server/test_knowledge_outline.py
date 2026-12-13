import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import build_g6x_outline as builder
import knowledge_outline as outline
import knowledge_store as store


class OutlineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = builder.build()

    def test_file_matches_the_banks(self):
        self.assertEqual(outline.OUTLINE.read_text(encoding="utf-8"), builder.dump(self.built))

    def test_every_point_sits_in_exactly_one_group(self):
        placed = [point for subject in self.built["subjects"] for unit in subject["units"]
                  for group in unit["groups"] for point in group["points"]]
        self.assertEqual(len(placed), len(set(placed)))
        self.assertEqual(set(placed), set(self.built["titles"]))
        self.assertEqual(len(placed), 226)
        self.assertEqual([subject["id"] for subject in self.built["subjects"]],
                         ["chinese", "math", "english"])

    def test_relations_are_explained_and_stay_inside_one_subject(self):
        for row in self.built["relations"]:
            self.assertIn(row["relation"], ("prerequisite", "related"))
            self.assertTrue(row["note"].strip())
            self.assertEqual(row["source"].split(".")[0], row["target"].split(".")[0])
            if row["relation"] == "related":
                self.assertLess(row["source"], row["target"])
        # 数学知识点表写了 K001 是 K003 的先修
        self.assertIn(("ma6x.k001", "ma6x.k003", "prerequisite"),
                      {(r["source"], r["target"], r["relation"]) for r in self.built["relations"]})

    def test_cycle_is_rejected(self):
        loop = [dict(source="a", target="b", relation="prerequisite"),
                dict(source="b", target="a", relation="prerequisite")]
        with self.assertRaises(ValueError):
            builder.check_acyclic(loop)

    def test_publish_is_idempotent_and_skips_unknown_points(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "k.db"
            path.touch()
            store.migrate(path)
            known = sorted(set(self.built["titles"]) - {"ma6x.k001"})   # 留一个有关系的知识点不进目录
            with store.connect(path) as db:
                with store.transaction(db):
                    db.executemany("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary)
                                      VALUES (?,?,'chinese','阅读','skill','摘要')""",
                                   [(kp, self.built["titles"][kp]) for kp in known])
                first = outline.publish_relations(db, self.built)
                second = outline.publish_relations(db, self.built)
                edges = db.execute("SELECT count(*) FROM kg_edge").fetchone()[0]
            self.assertEqual(first["inserted"], first["matched"])
            self.assertEqual(first["matched"] + first["skipped"], len(self.built["relations"]))
            self.assertGreater(first["skipped"], 0)
            self.assertEqual((second["inserted"], edges), (0, first["matched"]))

    def test_load_returns_none_without_a_file_and_reloads_on_change(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "outline.json"
            self.assertIsNone(outline.load(path))
            path.write_text(json.dumps({"n": 1}), encoding="utf-8")
            self.assertEqual(outline.load(path), {"n": 1})


if __name__ == "__main__":
    unittest.main()

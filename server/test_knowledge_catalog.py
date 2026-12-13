from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from knowledge_catalog import PILOT, publish, validate
from knowledge_curriculum import load_periods
from knowledge_store import connect, migrate


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.periods = load_periods()
        self.catalog = json.loads(PILOT.read_text(encoding="utf-8"))
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.db"
        self.path.touch()
        migrate(self.path)

    def test_real_period_has_full_coverage_and_idempotent_publication(self):
        with connect(self.path) as db:
            first = publish(db, self.catalog, self.periods)
            self.assertEqual((first["questions"], first["points"], first["mappings"]), (20, 18, 23))
            self.assertTrue(first["published"])
            self.assertFalse(publish(db, self.catalog, self.periods)["published"])
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (0,))
            bad = deepcopy(self.catalog)
            bad["points"][0]["summary"] = "编辑后的内容"
            with self.assertRaisesRegex(ValueError, "different content"):
                publish(db, bad, self.periods)

    def test_rejects_invalid_scope_and_metadata(self):
        for key, value in (("category", "unknown"), ("summary", " "), ("kind", "oral")):
            bad = deepcopy(self.catalog)
            bad["points"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate(bad, self.periods)
        for mutation in ("missing", "wrong_qid", "bad_weight", "duplicate"):
            bad = deepcopy(self.catalog)
            if mutation == "missing":
                bad["questions"].pop()
            elif mutation == "wrong_qid":
                bad["questions"][0]["qid"] += "-wrong"
            elif mutation == "bad_weight":
                bad["questions"][0]["points"][0]["weight_bp"] = 9999
            else:
                bad["questions"].append(bad["questions"][0])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate(bad, self.periods)

    def test_cycle_rolls_back_the_whole_catalogue(self):
        bad = deepcopy(self.catalog)
        edge = next(edge for edge in bad["edges"] if edge["relation"] == "part_of")
        bad["edges"].append({"source": edge["target"], "target": edge["source"], "relation": "part_of"})
        with connect(self.path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                publish(db, bad, self.periods)
            for table in ("kg_point", "kg_edge", "kg_mapping_version", "kg_catalog_release"):
                self.assertEqual(db.execute("SELECT count(*) FROM " + table).fetchone(), (0,))

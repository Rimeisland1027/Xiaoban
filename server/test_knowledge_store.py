import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import knowledge_store as store
import xiaoban_service as legacy


class KnowledgeStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.db"
        override = patch.object(legacy, "DB_PATH", str(self.path))
        override.start()
        self.addCleanup(override.stop)
        legacy.init_db()
        legacy.set_selection("fixture-lesson", 1)
        legacy.put_session(lesson_id="fixture-lesson", period_no=1, qid="q")
        legacy.bump_mastery("m", True)
        legacy.log_asked("q", "good")
        legacy.set_display(False, "", "fixture")

    def legacy_rows(self):
        with store.connect(self.path) as db:
            return [db.execute("SELECT * FROM " + table).fetchall()
                    for table in ("selection", "session", "mastery", "asked", "display")]

    def populate(self, db):
        db.executemany("INSERT INTO kg_student VALUES (?, ?, NULL, 1, 1)",
                       [("a", "A"), ("b", "B")])
        db.execute("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary)
                      VALUES ('p','Point','math','Calculation','skill','Summary')""")
        db.execute("""INSERT INTO kg_review_session VALUES
                      ('s','a','d','l',1,'formal',1,NULL,'active'),
                      ('test','a','d','l',1,'debug',1,NULL,'active')""")
        store.import_mapping(db, "v1", [("q", "p", 10000)], {"q"})

    def record(self, db, attempt="x", session="s", student="a", version="v1"):
        db.execute("""INSERT INTO kg_review_record
                      VALUES (?, ?, ?, 'formal', 'q', 'correct', 1, 1, ?, 'mastery_v1')""",
                   (attempt, session, student, version))

    def event(self, db, weight=10000):
        db.execute("INSERT INTO kg_review_event VALUES ('x','q','v1','p',?,500000,600000)",
                   (weight,))

    def state(self, db):
        db.execute("""INSERT INTO kg_user_knowledge
                      VALUES ('a','p',600000,1,1,1,1,1,'mastery_v1')""")

    def test_concurrent_migration_preserves_all_legacy_tables(self):
        before = self.legacy_rows()
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(store.migrate, [self.path] * 2)), [False, True])
        self.assertEqual(self.legacy_rows(), before)
        legacy.log_asked("q2", "weak")
        with store.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM asked").fetchone(), (2,))
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (0,))

    def test_failed_migration_rolls_back_and_rejects_unknown_version(self):
        with store.connect(self.path) as db:
            db.execute("CREATE TABLE kg_edge (prior TEXT)")
        with self.assertRaises(sqlite3.OperationalError):
            store.migrate(self.path)
        with store.connect(self.path) as db:
            self.assertEqual(db.execute("""SELECT name FROM sqlite_schema
                WHERE name LIKE 'kg_%'""").fetchall(), [("kg_edge",)])
            db.execute("DROP TABLE kg_edge")
        store.migrate(self.path)
        with store.connect(self.path) as db:
            db.execute("UPDATE kg_schema_history SET version=99 WHERE version=2")
        with self.assertRaises(ValueError):
            store.migrate(self.path)

    def test_mapping_import_repeat_conflict_and_failed_batch(self):
        store.migrate(self.path)
        with store.connect(self.path) as db:
            self.populate(db)
            self.assertFalse(store.import_mapping(db, "v1", [("q","p",10000)], {"q"}))
            for version, rows, error in [
                ("v1", [("other","p",10000)], ValueError),
                ("bad", [("q","p",9999)], ValueError),
                ("bad", [("unknown","p",10000)], ValueError),
                ("bad", [("q","p",5000), ("q","p",5000)], sqlite3.IntegrityError),
                ("bad", [("q","p",5000), ("q","z",5000)], sqlite3.IntegrityError),
            ]:
                with self.subTest(rows=rows), self.assertRaises(error):
                    store.import_mapping(db, version, rows, {"q","other"})
            self.assertEqual(db.execute("SELECT version FROM kg_mapping_version").fetchall(), [("v1",)])
            self.assertTrue(store.import_mapping(db, "v2", [("q","p",10000)], {"q"}))

    def test_attempt_event_state_constraints_and_atomicity(self):
        store.migrate(self.path)
        with store.connect(self.path) as db:
            self.populate(db)
            for session, student in [("s","b"), ("test","a")]:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.record(db, session=session, student=student)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE kg_review_session SET student_id='b' WHERE session_id='s'")
            with self.assertRaises(sqlite3.IntegrityError), store.transaction(db):
                self.record(db)
                self.event(db)
                self.state(db)
                self.state(db)
            for table in ("kg_review_record","kg_review_event","kg_user_knowledge"):
                self.assertEqual(db.execute("SELECT count(*) FROM " + table).fetchone(), (0,))
            with store.transaction(db):
                self.record(db)
                self.event(db)
                self.state(db)
            with self.assertRaises(sqlite3.IntegrityError):
                self.record(db)
            with self.assertRaises(sqlite3.IntegrityError):
                self.event(db)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE kg_review_event SET weight_bp=5000")
            self.record(db, "unmapped", version=None)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE kg_review_event SET attempt_id='unmapped'")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE kg_user_knowledge SET correct_count=2")

    def test_directed_cycles_and_related_edge_order(self):
        store.migrate(self.path)
        with store.connect(self.path) as db:
            db.executemany("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary)
                              VALUES (?, 't', 'math','c','skill','s')""", [("a",), ("b",), ("c",)])
            for relation in ("part_of", "prerequisite"):
                db.executemany("INSERT INTO kg_edge VALUES (?,?,?)",
                               [("a","b",relation), ("b","c",relation)])
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("INSERT INTO kg_edge VALUES ('c','a',?)", (relation,))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO kg_edge VALUES ('b','a','related')")

    def test_backup_and_restore_including_committed_wal(self):
        store.migrate(self.path)
        backup = self.path.with_name("backup.db")
        restored = self.path.with_name("restored.db")
        with store.connect(self.path) as db:
            db.execute("PRAGMA journal_mode=WAL")
            self.populate(db)
            with store.transaction(db):
                self.record(db)
                self.event(db)
                self.state(db)
            db.execute("BEGIN IMMEDIATE")
            self.record(db, "pending")
            store.copy_database(self.path, backup)
            db.rollback()
        store.copy_database(backup, restored)
        self.assertFalse(store.migrate(restored))
        with self.assertRaises(FileExistsError):
            store.copy_database(backup, restored)
        with store.connect(restored, readonly=True) as db:
            self.assertEqual(db.execute("SELECT attempt_id FROM kg_review_record").fetchall(), [("x",)])
            self.assertEqual(db.execute("SELECT score_after FROM kg_review_event").fetchone(), (600000,))
            self.assertEqual(db.execute("SELECT attempt_count FROM kg_user_knowledge").fetchone(), (1,))
            self.assertEqual(db.execute("SELECT verdict FROM asked").fetchone(), ("good",))


if __name__ == "__main__":
    unittest.main()

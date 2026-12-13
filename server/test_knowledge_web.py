"""The local knowledge view stays local, read-only and escaped."""
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

import knowledge_store as store
import knowledge_web as web


class KnowledgeWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.path, cls.demo = web.build_demo(cls.scratch.name)
        cls.server = web.ViewServer(cls.path, 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      kwargs={"poll_interval": 0.01}, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.scratch.cleanup()

    def fetch(self, route, base=None):
        try:
            with urlopen((base or self.base) + route, timeout=5) as response:
                return response.status, response.read().decode("utf-8")
        except HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_dashboard_lists_the_student(self):
        status, body = self.fetch("/")
        self.assertEqual(status, 200)
        self.assertIn(self.demo["student_name"], body)
        self.assertIn("知识点", body)
        self.assertIn(f'/student/{self.demo["student_id"]}', body)

    def test_student_page_shows_mastery_and_records(self):
        status, body = self.fetch(f'/student/{self.demo["student_id"]}')
        self.assertEqual(status, 200)
        self.assertIn("知识点掌握", body)
        self.assertIn("最近答题", body)
        self.assertIn("复习会话", body)
        self.assertIn("已完成", body)
        self.assertIn("掌握度", body)

    def test_points_page_lists_the_catalogue(self):
        status, body = self.fetch("/points")
        self.assertEqual(status, 200)
        self.assertIn("知识点目录", body)
        self.assertIn("zh.g3s.u1.l01", body)

    def test_unknown_routes_are_404(self):
        self.assertEqual(self.fetch("/student/nope")[0], 404)
        self.assertEqual(self.fetch("/nope")[0], 404)

    def test_student_names_are_escaped(self):
        with store.connect(self.path) as db, store.transaction(db):
            db.execute("""INSERT INTO kg_student(student_id,display_name,grade,created_at)
                          VALUES ('xss','<script>alert(1)</script>','三年级',0)""")
        status, body = self.fetch("/student/xss")
        self.assertEqual(status, 200)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("&lt;script&gt;", body)

    def test_unmigrated_or_missing_database_is_reported(self):
        with TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.db"
            empty.touch()
            server = web.ViewServer(empty, 0)
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01},
                             daemon=True).start()
            try:
                status, body = self.fetch("/", f"http://127.0.0.1:{server.server_port}")
            finally:
                server.shutdown()
                server.server_close()
            self.assertEqual(status, 503)
            self.assertIn("未迁移", body)
            missing = Path(tmp) / "missing.db"
            server = web.ViewServer(missing, 0)
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01},
                             daemon=True).start()
            try:
                status, body = self.fetch("/", f"http://127.0.0.1:{server.server_port}")
            finally:
                server.shutdown()
                server.server_close()
            self.assertEqual(status, 503)
            self.assertIn("不存在", body)


if __name__ == "__main__":
    unittest.main()

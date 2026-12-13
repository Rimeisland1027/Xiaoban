from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import knowledge_store as store
from knowledge_identity import IdentityServer, PREFIX, provision


class IdentityTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.db"
        self.db.touch()
        # Exercise the upgrade from the shipped T02 migration.
        with patch.object(store, "MIGRATIONS", (1,)):
            store.migrate(self.db)
        self.assertTrue(store.migrate(self.db))
        self.assertFalse(store.migrate(self.db))
        with store.connect(self.db) as db:
            self.guardian = provision(db, "guardian")
            self.other = provision(db, "guardian")
            self.device = provision(db, "device", self.guardian["guardian_id"])
            self.other_device = provision(db, "device", self.other["guardian_id"])
        server = IdentityServer(self.db, 0)
        self.addCleanup(server.server_close)
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}" + PREFIX

    def call(self, route, credential=None, payload=None):
        headers = {"Authorization": "Bearer " + credential["token"]} if credential else {}
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.url + route, data, headers)
        try:
            response = urlopen(request, timeout=4)
        except HTTPError as exc:
            response = exc
        with closing(response):
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            return response.code, json.load(response)

    def student(self, guardian, name):
        status, data = self.call("/students", guardian, {"display_name": name})
        self.assertEqual(status, 201)
        return data["student_id"]

    def select(self, student_id, guardian=None, device=None, **overrides):
        return self.call("/selection", guardian or self.guardian, {
            "student_id": student_id, "device_id": (device or self.device)["device_id"],
            "lesson_id": "YW-G3S-U1-L01", "period_no": 1, **overrides
        })

    def test_student_scope_and_forged_student_or_device(self):
        a = self.student(self.guardian, "A")
        b = self.student(self.other, "B")
        self.assertEqual(self.call("/students")[0], 401)
        self.assertEqual(self.call("/students", {"token": self.guardian["guardian_id"]})[0], 401)
        self.assertEqual(self.call("/students", self.device)[0], 401)
        self.assertEqual(self.call("/students", self.guardian)[1]["students"][0]["student_id"], a)
        self.assertEqual(self.call("/students/" + b, self.guardian)[0], 404)
        self.assertEqual(self.select(b)[0], 404)
        self.assertEqual(self.select(a, device=self.other_device)[0], 404)
        self.assertEqual(self.select(a, period_no=True)[0], 400)
        self.assertEqual(self.call("/students", self.guardian, {"display_name": "X", "student_id": b})[0], 400)
        with store.connect(self.db) as db:
            db.execute("UPDATE kg_guardian SET active=0 WHERE guardian_id=?", (self.guardian["guardian_id"],))
        self.assertEqual(self.call("/students", self.guardian)[0], 401)
        self.assertEqual(self.call("/device/session", self.device)[0], 401)

    def test_switch_reconnect_replay_and_forged_session(self):
        a = self.student(self.guardian, "A")
        b = self.student(self.guardian, "B")
        first = self.select(a)[1]
        self.assertEqual(self.call("/device/selection", self.device)[1]["student_id"], a)
        self.assertEqual(self.call("/device/start", self.other_device, first)[0], 404)
        self.assertEqual(self.call("/device/start", self.device, dict(first, student_id=b))[0], 400)
        self.assertEqual(self.call("/device/start", self.device, dict(first, mode="debug"))[0], 400)
        with ThreadPoolExecutor(max_workers=2) as pool:
            first_start, replay = list(pool.map(
                lambda _: self.call("/device/start", self.device, first), range(2)))
        self.assertEqual(first_start, replay)
        self.assertEqual(first_start[1]["student_id"], a)
        second = self.select(b)[1]
        self.assertEqual(self.call("/device/session", self.device)[1]["session"], first_start[1])
        self.assertEqual(self.call("/device/start", self.device, second)[0], 409)
        cancel = {"session_id": first["selection_id"]}
        self.assertEqual(self.call("/device/cancel", self.other_device, cancel)[0], 404)
        self.assertEqual(self.call("/device/cancel", self.device, cancel)[1]["status"], "cancelled")
        self.assertEqual(self.call("/device/start", self.device, first)[0], 409)
        self.assertEqual(self.call("/device/start", self.device, second)[1]["student_id"], b)
        self.assertEqual(self.call("/device/cancel", self.device, cancel)[1]["status"], "cancelled")
        self.assertEqual(self.call("/device/session", self.device)[1]["session"]["student_id"], b)

    def test_learning_records_are_scoped_and_debug_is_rejected(self):
        a = self.student(self.guardian, "A")
        b = self.student(self.other, "B")
        session_a = self.call("/device/start", self.device, self.select(a)[1])[1]
        selection_b = self.select(b, self.other, self.other_device)[1]
        session_b = self.call("/device/start", self.other_device, selection_b)[1]
        with store.connect(self.db) as db, store.transaction(db):
            db.execute("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary)
                          VALUES ('p','P','chinese','word','skill','S')""")
            db.execute("""INSERT INTO kg_review_session
                          VALUES ('debug',?,?,'YW-G3S-U1-L01',1,'debug',0,NULL,'active')""",
                       (a, self.device["device_id"]))
            # Fixture scores stand in for the T05 writer.
            db.executemany("""INSERT INTO kg_user_knowledge VALUES
                              (?,'p',?,1,?,1,1,?,'mastery_v1')""",
                           [(a, 600000, 1, 1), (b, 425000, 0, None)])
            for sid, student in [(session_a["session_id"], b), ("debug", a)]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("""INSERT INTO kg_review_record VALUES
                                  ('x',?,?,'formal','q','correct',1,1,NULL,'mastery_v1')""",
                               (sid, student))
            for session in (session_a, session_b):
                db.execute("""INSERT INTO kg_review_record VALUES
                              (?,?,?,'formal','q','correct',1,1,NULL,'mastery_v1')""",
                           ("attempt-" + session["session_id"], session["session_id"], session["student_id"]))
            self.assertEqual(dict(db.execute("SELECT student_id,mastery_score FROM kg_user_knowledge")),
                             {a: 600000, b: 425000})
            self.assertEqual(db.execute("SELECT count(*) FROM kg_review_record").fetchone(), (2,))

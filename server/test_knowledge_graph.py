import json
from http.server import ThreadingHTTPServer
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import knowledge_store as store
import local_gateway
import test_knowledge_identity as base


class GraphTests(unittest.TestCase):
    setUp = base.IdentityTests.setUp
    student = base.IdentityTests.student
    call = base.IdentityTests.call

    def seed(self):
        a = self.student(self.guardian, "学生甲")
        b = self.student(self.other, "学生乙")
        with store.connect(self.db) as db, store.transaction(db):
            db.executemany("""INSERT INTO kg_point(kp_id,title,subject,category,kind,summary)
                              VALUES (?,?,'chinese','拼音',?,'摘要')""",
                           [("a","坝","pronunciation"), ("b","发音技巧","skill"), ("c","未学习","skill")])
            db.executemany("INSERT INTO kg_edge VALUES (?,?,'related')", [("a","b"), ("a","c")])
            db.executemany("""INSERT INTO kg_user_knowledge VALUES
                              (?,?,?,1,1,1,1,1,'mastery_v1')""",
                           [(a,"a",600000), (a,"b",800000), (b,"a",920000)])
            db.execute("""INSERT INTO kg_review_session VALUES
                         ('s',?,?,'l',1,'formal',0,NULL,'active')""", (a,self.device["device_id"]))
            db.execute("""INSERT INTO kg_review_record VALUES
                         ('attempt','s',?,'formal','q','correct',1,1,NULL,'mastery_v1')""", (a,))
        return "/students/" + a, "/students/" + b

    def test_graph_filters_stats_and_related_points(self):
        a, b = self.seed()
        status, result = self.call(a + "/graph", self.guardian)
        self.assertEqual(status, 200)
        self.assertEqual(result["stats"]["attempt_count"], 1)
        self.assertEqual(result["stats"]["knowledge_evidence_count"], 2)
        self.assertEqual(result["stats"]["knowledge_count"], 2)
        self.assertEqual(self.call(a + "/summary", self.guardian)[1]["stats"], result["stats"])
        self.assertEqual(result["visible_knowledge_count"], 2)
        nodes = {node["id"]: node for node in result["nodes"]}
        self.assertNotIn("mastery_score", nodes["subject:chinese"])
        self.assertEqual(nodes["kp:a"]["mastery_score"], 60)
        self.assertFalse(nodes["kp:a"]["evidence_sufficient"])
        self.assertEqual(self.call(b + "/points/a", self.other)[1]["point"]["mastery_score"], 92)
        self.assertEqual(self.call(a + "/points/a", self.guardian)[1]["related"][0]["kp_id"], "b")
        self.assertEqual(self.call(a + "/points/c", self.guardian)[0], 404)
        filtered = self.call(a + "/graph?subject=chinese&kind=skill&level=proficient", self.guardian)[1]
        self.assertEqual(filtered["visible_knowledge_count"], 1)
        self.assertEqual(filtered["stats"], result["stats"])
        ids = {node["id"] for node in filtered["nodes"]}
        self.assertEqual(ids, {"subject:chinese", "category:chinese:拼音", "kp:b"})
        self.assertTrue(all(edge["source"] in ids and edge["target"] in ids for edge in filtered["edges"]))
        no_match = self.call(a + "/graph?subject=math", self.guardian)[1]
        self.assertEqual((no_match["nodes"], no_match["edges"]), ([], []))

    def test_auth_empty_and_invalid_queries(self):
        a, b = self.seed()
        for suffix in ("/graph", "/summary", "/points/a"):
            self.assertEqual(self.call(a + suffix)[0], 401)
            self.assertEqual(self.call(b + suffix, self.guardian)[0], 404)
            self.assertEqual(self.call(a + suffix, self.device)[0], 401)
        for query in ("?subject=", "?level=none", "?subject=math&subject=english", "?key=other"):
            with self.subTest(query=query):
                self.assertEqual(self.call(a + "/graph" + query, self.guardian)[0], 400)
        empty = self.student(self.guardian, "空档案")
        status, data = self.call("/students/" + empty + "/graph", self.guardian)
        self.assertEqual((status, data["nodes"], data["stats"]["attempt_count"]), (200, [], 0))

    def test_same_origin_gateway_keeps_authorization_and_route_boundaries(self):
        a, _ = self.seed()
        gateway = ThreadingHTTPServer(("127.0.0.1", 0), local_gateway.Handler)
        self.addCleanup(gateway.server_close)
        gateway.knowledge_base = self.url.removesuffix("/api/knowledge/v1")
        worker = Thread(target=gateway.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(gateway.shutdown)
        origin = f"http://127.0.0.1:{gateway.server_port}/xiaoban"
        route = origin + "/api/knowledge/v1" + a + "/graph"
        auth = {"Authorization": "Bearer " + self.guardian["token"]}
        with urlopen(Request(route, headers=auth), timeout=4) as response:
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(json.load(response)["visible_knowledge_count"], 2)
        for target, data, headers, status in (
            (route, None, {}, 401),
            (route, None, {**auth, "Host":"192.168.1.2"}, 403),
            (route, b"{}", auth, 404),
            (origin + "/api/knowledge/v1/device/session", None, auth, 404),
        ):
            with self.assertRaises(HTTPError) as raised:
                urlopen(Request(target, data=data, headers=headers), timeout=4)
            self.assertEqual(raised.exception.code, status)
            raised.exception.close()
        for asset in ("/", "/debug.html", "/knowledge.html", "/knowledge.css", "/knowledge.js"):
            with urlopen(origin + asset, timeout=4) as response:
                self.assertEqual(response.status, 200)

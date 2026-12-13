"""Run from the project root: python -m unittest discover -s server -p test_tutor_handoff.py"""

import asyncio
import importlib.util
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import xiaoban_service as service


ROOT = Path(__file__).resolve().parents[1]


class DebugTests(unittest.TestCase):
    def test_all_questions_can_be_dispatched_without_formal_session(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            service, DB_PATH=tmp + "/test.db", CARD_DIR=tmp,
            DEBUG_TOKEN="test-key", DEBUG_DEVICE="test-device", _debug_run=None,
        ):
            service.load_kb()
            service.init_db()
            for qid in service._qindex:
                with self.subTest(qid=qid):
                    run = service.queue_debug_question(qid)
                    out, code = service.dispatch_debug_action(
                        "test-device", {"id": run["id"], "action": "claim"})
                    self.assertEqual((code, out["qid"]), (200, qid))
                    self.assertTrue(out["say"])
            self.assertIsNone(service.get_selection())
            self.assertIsNone(service.get_session())

    def test_web_dispatch_voice_answer_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            service, DB_PATH=tmp + "/test.db", CARD_DIR=tmp,
            DEBUG_TOKEN="test-key", DEBUG_DEVICE="test-device", _debug_run=None,
        ):
            service.load_kb()
            service.init_db()
            http = service.ThreadingHTTPServer(("127.0.0.1", 0), service.Handler)
            worker = threading.Thread(target=http.serve_forever)
            worker.start()
            base = f"http://127.0.0.1:{http.server_port}/api"
            operator = {"Authorization": "Bearer test-key"}
            device = {"X-Xiaoban-Debug-Device": "test-device"}

            def request(path, body=None, headers=None):
                data = None if body is None else json.dumps(body).encode()
                req = urllib.request.Request(base + path, data=data, headers=headers or {})
                with urllib.request.urlopen(req, timeout=5) as response:
                    return json.load(response)

            audio = ModuleType("core.handle.sendAudioHandle")
            audio.sendAudioMessage = audio.send_tts_message = AsyncMock()
            dto = ModuleType("core.providers.tts.dto.dto")
            dto.SentenceType = object()
            spec = importlib.util.spec_from_file_location(
                "debug_flow", ROOT / "firmware/xiaozhi_tutor/server/tutorFlow.py")
            flow = importlib.util.module_from_spec(spec)
            with patch.dict(sys.modules, {audio.__name__: audio, dto.__name__: dto}):
                spec.loader.exec_module(flow)
            flow.BASE = base
            conn = SimpleNamespace(
                headers={"client-id": "test-device"}, tts=object(), sleep_pending=False,
                stop_event=threading.Event(), close=AsyncMock(), logger=MagicMock(),
            )

            async def answer_on_device(run_id):
                await flow.tutor_debug_wake(conn, flow.DEBUG_PREFIX + run_id)
                self.assertEqual(conn.tutor_stage, "debug")
                self.assertEqual(request("/display.json", headers=device)["card"], 1)
                self.assertEqual(request("/debug/run?id=" + run_id, headers=operator)["phase"], "ready")
                self.assertTrue(await flow.tutor_handle(conn, ""))
                self.assertTrue(await flow.tutor_handle(conn, "我读的是坝。"))

            try:
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    request("/debug/questions")
                self.assertEqual(denied.exception.code, 401)
                denied.exception.close()
                questions = request("/debug/questions", headers=operator)["questions"]
                self.assertEqual({q["qid"] for q in questions}, set(service._qindex))
                qid = "YW-G3S-U1-L01-P1-M1-Q1"
                run = request("/debug/run", {"qid": qid}, operator)
                self.assertNotIn("debug_id", request("/display.json"))
                self.assertEqual(request("/display.json", headers=device)["debug_id"], run["id"])
                with self.assertRaises(urllib.error.HTTPError) as wrong_device:
                    request("/debug/device", {"id": run["id"], "action": "claim"})
                self.assertEqual(wrong_device.exception.code, 403)
                wrong_device.exception.close()
                with patch.object(flow, "_speak", new_callable=AsyncMock, return_value=True) as speak:
                    asyncio.run(answer_on_device(run["id"]))
                    self.assertEqual(conn.tutor_qid, qid)
                    self.assertEqual(conn.tutor_answer_mode, "reading")
                    self.assertEqual(speak.await_args_list[0].args[1], service.speech_stem(service._qindex[qid]))
                    self.assertEqual(speak.await_args_list[-1].args[1], "答对了。")
                conn.close.assert_awaited_once()
                report = request("/debug/run?id=" + run["id"], headers=operator)
                self.assertEqual((report["phase"], report["verdict"]), ("done", "good"))
                self.assertIsNone(service.get_session())
                with closing(sqlite3.connect(service.DB_PATH)) as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM mastery").fetchone()[0], 0)
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM asked").fetchone()[0], 0)
            finally:
                http.shutdown()
                worker.join()
                http.server_close()


class SelectionTests(unittest.TestCase):
    def test_legacy_selection_and_concurrent_claims(self):
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            service, DB_PATH=tmp + "/test.db", CARD_DIR=tmp,
            KB_PATH=str(ROOT / "knowledge_base/yuwen_g3s_unit1.json"),
            PINYIN_PATH=str(ROOT / "server/pinyin_map.json"),
        ):
            service.load_kb()
            lesson = service._lessons[0]["lesson_id"]
            with sqlite3.connect(service.DB_PATH) as conn:
                conn.execute("CREATE TABLE selection(id INTEGER PRIMARY KEY, lesson_id TEXT, "
                             "period_no INTEGER, updated_at REAL, updated_by TEXT)")
                conn.execute("INSERT INTO selection VALUES (1,?,1,1,'parent')", (lesson,))
            conn.close()
            service.init_db()
            http = service.ThreadingHTTPServer(("127.0.0.1", 0), service.Handler)
            worker = threading.Thread(target=http.serve_forever)
            worker.start()
            base = "http://127.0.0.1:%d/api/" % http.server_port

            def request(path, body=None):
                data = None if body is None else json.dumps(body).encode()
                with urllib.request.urlopen(base + path, data=data, timeout=5) as response:
                    return json.load(response)

            try:
                self.assertEqual(request("display.json")["auto"], 0)
                self.assertTrue(request("confirm_prompt")["selected"])
                with ThreadPoolExecutor(max_workers=4) as pool:
                    claims = list(pool.map(request, ["confirm_prompt?consume=1"] * 4))
                self.assertEqual(sum(c["selected"] for c in claims), 1)
                self.assertEqual(request("display.json")["auto"], 0)
                self.assertTrue(request("select", {"lesson_id": lesson, "period_no": 1})["ok"])
                self.assertTrue(request("confirm_prompt?consume=1")["selected"])
                start = request("start", {})
                self.assertTrue(start["ok"])
                self.assertEqual(start["answer_mode"], "reading")
                self.assertEqual(start["card_chars"], "坝")
                self.assertEqual(start["card_pinyin"], "")
                self.assertNotIn("坝", start["say"])
                with urllib.request.urlopen(base.removesuffix("/api/") + start["card_url"], timeout=5) as card:
                    self.assertEqual(len(card.read()), 16200)
                repeat = request("answer_text", {"text": "再说一遍"})
                self.assertEqual(repeat["qid"], start["qid"])
                self.assertNotIn("坝", repeat["say"])
                for text in ("", "ba"):
                    unclear = request("answer_text", {"text": text})
                    self.assertEqual(unclear["qid"], start["qid"])
                    self.assertEqual(request("status")["session"]["attempt"], 0)
                wrong = request("answer_text", {"text": "八"})
                self.assertEqual(wrong["qid"], start["qid"])
                self.assertIn("我读的是", wrong["say"])
                self.assertNotIn("坝", wrong["say"])
                response = request("answer_text", {"text": "我读的是爸。"})
                self.assertTrue(response["ok"])
                self.assertNotEqual(response.get("qid"), start["qid"])
                self.assertEqual(request("status")["session"]["good_n"], 1)
                self.assertEqual(response["answer_mode"], "chinese_character_choice")
                for text in ("", "S", "帅"):
                    unclear = request("answer_text", {"text": text})
                    self.assertEqual(unclear["qid"], response["qid"])
                    self.assertIn("我选", unclear["say"])
                    self.assertEqual(request("status")["session"]["attempt"], 0)
                question = service._qindex[response["qid"]]
                for text in ("选C。", "选c", "选 C", "选ｃ", "我选 C", "答案是C", "摔"):
                    self.assertEqual(service.judge(question, text), "good", text)
                self.assertEqual(service.judge(question, "选 b"), "weak")
                self.assertEqual(service.judge(question, "我选焰"), "weak")
                progressed = request("answer_text", {"text": "选C。"})
                self.assertNotEqual(progressed["qid"], response["qid"])
                self.assertEqual(request("status")["session"]["good_n"], 2)
                service.set_display(True, "/test-card")
                previous_rev = request("display.json")["rev"]
                request("reset", {})
                display = request("display.json")
                self.assertEqual((display["card"], display["card_url"]), (0, ""))
                self.assertGreater(display["rev"], previous_rev)
                self.assertIsNone(request("status")["session"])

                english = [lesson for lesson in request("lessons")["lessons"]
                           if lesson["subject"] == "英语" and lesson["book"] == "三年级上册"]
                self.assertEqual(len(english), 14)
                self.assertEqual(sum(q["_subject"] == "英语" and q["_book"] == "三年级上册"
                                     for q in service._qindex.values()), 163)
                lesson = english[0]["lesson_id"]
                self.assertTrue(request("select", {"lesson_id": lesson, "period_no": 1})["ok"])
                self.assertIn("英语", request("confirm_prompt?consume=1")["say"])
                start = request("start", {})
                self.assertEqual(start["answer_mode"], "english")
                self.assertEqual(start["card_url"], "")
                self.assertEqual(start["say"], "跟我读一遍：Hello!")
                for transcript in ("", "Hi"):
                    retry = request("answer_text", {"text": transcript})
                    self.assertEqual(retry["qid"], start["qid"])
                second = request("answer_text", {"text": "HELLO!"})
                self.assertEqual(second["index"], 2)
                # 全量复习：一直翻到结束，而不是只做每个模块一题
                last = second
                for _ in range(40):
                    last = request("answer_text", {"text": "下一题"})
                    if last.get("done"):
                        break
                self.assertTrue(last.get("done"))

                maths = [lesson for lesson in request("lessons")["lessons"]
                         if lesson["subject"] == "数学" and lesson["book"] == "三年级上册"]
                self.assertEqual(len(maths), 15)
                self.assertEqual(sum(q["_subject"] == "数学" and q["_book"] == "三年级上册"
                                     for q in service._qindex.values()), 149)
                lesson = maths[0]["lesson_id"]
                self.assertTrue(request("select", {"lesson_id": lesson, "period_no": 1})["ok"])
                confirm = request("confirm_prompt?consume=1")["say"]
                self.assertEqual(confirm, "今天学的是数学，秒的认识。对吗？")
                start = request("start", {})
                self.assertTrue(start["ok"])
                self.assertEqual(start["answer_mode"], "math")
                self.assertEqual((start["card_url"], start["card_chars"]), ("", ""))
                self.assertIn("钟面上最长最细的那根针叫什么针？", start["say"])
                self.assertNotIn("屏显", start["say"])
                for transcript in ("", "。"):
                    unclear = request("answer_text", {"text": transcript})
                    self.assertEqual((unclear["qid"], unclear["answer_mode"]), (start["qid"], "math"))
                    self.assertIn("我没听清", unclear["say"])
                    self.assertEqual(request("status")["session"]["attempt"], 0)
                retry = request("answer_text", {"text": "分针"})
                self.assertEqual(retry["qid"], start["qid"])
                self.assertTrue(retry["say"].startswith("再试一次：想想走得最快的那根针。"))
                explained = request("answer_text", {"text": "还是分针"})
                self.assertNotEqual(explained["qid"], start["qid"])
                self.assertTrue(explained["say"].startswith("没关系，这个这样记：秒针最长最细"))
                # 全量复习：45 题一路翻到结束
                last = explained
                for _ in range(60):
                    last = request("answer_text", {"text": "下一题"})
                    if last.get("done"):
                        break
                self.assertTrue(last.get("done"))
                self.assertEqual(request("status")["session"]["good_n"], 0)
            finally:
                http.shutdown()
                worker.join()
                http.server_close()

    def test_english_grading(self):
        service.load_kb()
        cases = (
            ("L01-P1-M1-Q3", "我选 C。", "good"),
            ("L01-P1-M1-Q3", "Hello!", "good"),
            ("L01-P1-M1-Q3", "B", "weak"),
            ("L01-P1-M1-Q5", "Hello!", "fuzzy"),
            ("L01-P1-M1-Q5", "Hi! I’m Lily.", "good"),
            ("L03-P1-M1-Q3", "居", "fuzzy"),
            ("L05-P1-M1-Q5", "I have a pen. I have a pen.", "fuzzy"),
            ("L05-P1-M1-Q5", "I have a pen. I have an eraser.", "good"),
            ("L06-P1-M1-Q5", "pencil, crayon", "fuzzy"),
            ("L06-P1-M1-Q5", "pencil, pen, crayon", "good"),
            ("L06-P1-M2-Q5", "Are you Tutu? Who's there?", "fuzzy"),
        )
        for qid, transcript, expected in cases:
            with self.subTest(qid=qid, transcript=transcript):
                self.assertEqual(service.judge(service._qindex["EN-G3S-U1-" + qid], transcript),
                                 expected)

    def test_reading_checks_tones_and_uses_word_context(self):
        reading = service.READING_ITEMS
        for value in ("跤", "交", "我读的是焦。", "jiāo", "jiao1"):
            self.assertEqual(service.judge_reading(reading["L01-P1-M1-Q3"], value), "good")
        self.assertEqual(service.judge_reading(reading["L01-P1-M1-Q3"], "教"), "unclear")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q1"], "黄"), "weak")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q2"], "假"), "unclear")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q2"], "放假"), "good")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q2"], "放架"), "good")
        self.assertEqual(service.judge_reading(reading["L03-P1-M1-Q2"], "背颂"), "good")
        self.assertEqual(service.judge_reading(reading["L01-P1-M1-Q4"], "平坝凤尾竺洁白"), "good")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q4"], "shang5"), "good")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q4"], "衣商"), "weak")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q3"], "jia4 jia3"), "weak")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q3"], "jiǎ"), "unclear")
        self.assertEqual(service.judge_reading(reading["L02-P1-M1-Q3"], "jiǎ jià"), "good")
        self.assertEqual(service.judge_reading(reading["L03-P1-M1-Q3"], "圈出羊圈"), "good")

    def test_reading_judges_target_only_and_waits_for_unfinished_words(self):
        # 2026-12-12 真机转写：读对却判错、读一半被拆错。
        items = {
            "zha": (("眨眼", "眨", "zhǎ"), ("元宵", "宵", "xiāo")),
            "tiao": (("迢迢", "迢", "tiáo"), ("擢素手", "擢", "zhuó")),
            "bi": (("剔出", "剔", "tī"), ("奄奄待毙", "毙", "bì")),
        }
        cases = (
            ("zha", "眨眼远宵", "good"),       # 非考查字「元」只核对音节
            ("bi", "踢出咽烟待毙", "good"),     # 非考查字「奄奄」只核对音节
            ("tiao", "乔条", "unclear"),       # 只读了迢迢：请读完整，不判错
            ("tiao", "乔条擢素手", "good"),     # 叠词里听到一次正确读音
            ("tiao", "迢迢擢素手", "good"),
            ("zha", "大象天空", "weak"),       # 故意答错仍然记错
            ("zha", "茶眼远宵", "weak"),       # 考查字仍严格核对
            ("zha", "眨眼", "unclear"),
        )
        for key, transcript, expected in cases:
            with self.subTest(transcript=transcript):
                self.assertEqual(service.judge_reading(items[key], transcript), expected)

    def test_reading_feedback_says_only_correct_words_with_tts_pinyin(self):
        items = (("眨眼", "眨", "zhǎ"), ("元宵", "宵", "xiāo"))
        say = service.reading_answer_say(items)
        self.assertEqual(say, "正确的读音是：眨眼，元宵。")
        self.assertIn("{奄|[y][ǎn]}{奄|[y][ǎn]}", service.reading_answer_say((("奄奄待毙", "毙", "bì"),)))
        self.assertEqual(service.plain_say(say), "正确的读音是：眨眼，元宵。")
        for value, mark in (("tiáo", "[t][iáo]"), ("zhuó", "[zh][uó]"), ("lüè", "[l][vè]"),
                            ("shang5", "[sh][ang]"), ("jia4", "[j][ià]"), ("mò", "[m][ò]"),
                            ("yuán", "[y][uán]"), ("huái", "[h][uái]"), ("liú", "[l][iú]")):
            self.assertEqual(service.tts_pinyin(value), mark, value)
        service.load_kb()
        for qid, q in service._qindex.items():
            for word, char, expected in service.reading_items(q):
                with self.subTest(qid=qid, pinyin=expected):
                    say = service.reading_answer_say(((word, char, expected),))
                    if len(word)==1 or word in ("钥匙","衣裳","萝卜"):
                        self.assertNotIn("{",say)
                    self.assertEqual(service.plain_say(say), "正确的读音是：%s。" % word)

    def test_homophone_answers_count_as_correct(self):
        service.load_kb()
        q = service._qindex["YW-G3S-U1-L01-P1-M2-Q3"]
        self.assertEqual(service.judge(q, "左边是青，右边是争"), "good")
        self.assertEqual(service.judge(q, "左边是氢，右边是蒸"), "good")
        self.assertEqual(service.judge(q, "左边念轻，右边念轻"), "fuzzy")
        self.assertEqual(service.judge(q, "右边是争"), "fuzzy")
        self.assertEqual(service.judge(q, "左边是耳，右边是正"), "fuzzy")
        self.assertTrue(service._spoken_match("早晨", "早辰"))
        self.assertTrue(service._spoken_match("鲜艳", "先艳"))
        self.assertFalse(service._spoken_match("早晨", "晚上"))

    def test_math_grading(self):
        service.load_kb()
        cases = (
            ("L01-P1-M1-Q2", "十二个大格", "good"), ("L01-P1-M1-Q2", "60", "weak"),
            # 题库备注：只说大格数算接近
            ("L01-P1-M1-Q3", "三个大格", "fuzzy"), ("L01-P1-M1-Q3", "十五分钟", "good"),
            ("L01-P1-M1-Q4", "我选B。", "good"), ("L01-P1-M1-Q4", "30秒", "good"),
            ("L01-P1-M1-Q4", "不是A，是B", "good"), ("L01-P1-M1-Q4", "不是30秒，是6秒", "weak"),
            # 说 18 不等于说对 180
            ("L02-P1-M1-Q4", "18", "weak"), ("L02-P1-M1-Q4", "180分", "good"),
            ("L01-P1-M1-Q5", "秒针最长最细，时针最短最粗，秒针最快，时针最慢", "good"),
            ("L01-P1-M1-Q5", "秒针最快", "fuzzy"),
            ("L01-P1-M1-Q5", "时针最快，秒针最慢", "weak"),
            ("L01-P1-M2-Q4", "没错", "good"), ("L01-P1-M2-Q4", "我觉得不对", "weak"),
            ("L01-P1-M3-Q4", "对", "good"), ("L01-P1-M3-Q4", "是错的", "weak"),
            ("L01-P1-M2-Q5", "眨一下眼，跑步比赛用秒", "good"),
            ("L01-P1-M2-Q5", "拍一下手", "fuzzy"), ("L01-P1-M2-Q5", "吃饭", "weak"),
            ("L02-P1-M2-Q2", "一百秒", "good"), ("L02-P1-M2-Q2", "1分40秒", "fuzzy"),
            ("L02-P1-M2-Q5", "一分四十秒", "good"), ("L02-P1-M2-Q5", "100秒", "weak"),
            ("L03-P1-M1-Q1", "8点05到8点20，15分钟", "good"), ("L03-P1-M1-Q1", "20分钟", "weak"),
            ("L03-P1-M2-Q1", "9点50", "good"), ("L03-P1-M2-Q1", "九点五十", "good"),
            ("L03-P1-M2-Q1", "差10分钟到10点", "good"), ("L03-P1-M2-Q1", "10点", "weak"),
            ("L03-P1-M2-Q1", "50分钟", "weak"),
            ("L03-P1-M2-Q3", "八点半", "good"), ("L03-P1-M2-Q3", "8点50", "weak"),
            ("L03-P1-M2-Q4", "在上第三节课", "weak"), ("L03-P1-M2-Q4", "在上第二节课", "good"),
            ("L03-P1-M2-Q5", "十一点十五开始，十一点五十五结束", "good"),
            ("L03-P1-M2-Q5", "11点15", "fuzzy"), ("L03-P1-M2-Q5", "11点05", "weak"),
            ("L04-P1-M1-Q1", "小时", "good"), ("L04-P1-M1-Q1", "分钟", "weak"),
            ("L04-P1-M1-Q3", "分钟", "good"), ("L04-P1-M1-Q3", "用分", "good"),
            ("L04-P1-M1-Q3", "小时", "weak"),
            ("L04-P1-M1-Q5", "小明，他只用了9秒", "good"), ("L04-P1-M1-Q5", "小明", "fuzzy"),
            ("L04-P1-M1-Q5", "小刚最快", "weak"),
            ("L04-P1-M2-Q2", "一样大", "good"), ("L04-P1-M2-Q2", "不一样大", "weak"),
            ("L04-P1-M2-Q4", "65秒不大，1分15秒大", "good"),
            ("L04-P1-M2-Q4", "1分15秒没有65秒大", "weak"), ("L04-P1-M2-Q4", "65秒大", "weak"),
            ("L04-P1-M2-Q4", "一样大", "weak"), ("L04-P1-M2-Q4", "75秒", "good"),
            ("L04-P1-M2-Q5", "9分最大，然后是90秒，最后是1分15秒", "good"),
            ("L04-P1-M2-Q5", "9分、1分15秒、90秒", "fuzzy"),
            ("L04-P1-M2-Q5", "90秒最大", "weak"),
            ("L01-P1-M1-Q2", "", "unclear"),
        )
        for qid, transcript, expected in cases:
            with self.subTest(qid=qid, transcript=transcript):
                self.assertEqual(service.judge(service._qindex["MA-G3S-U1-" + qid], transcript), expected)

    def test_math_speech(self):
        service.load_kb()
        speech = lambda text: service.speech_math(text)
        self.assertEqual(speech("口头补全算式：20减5等于___，所以经过15分钟。"),
                         "20减5等于多少，所以经过15分钟。")
        self.assertEqual(speech("小明8:05离家，8:20到校。"), "小明八点零五离家，八点二十到校。")
        self.assertEqual(speech("电影9:10开始，9:40结束。"), "电影九点十分开始，九点四十结束。")
        self.assertEqual(speech("9:00可以看成8时60分。"), "九点可以看成八点六十分。")
        self.assertEqual(speech("1分40秒=60秒+40秒。"), "1分40秒等于60秒加40秒。")
        self.assertEqual(speech("540>90>75。"), "540大于90大于75。")
        self.assertEqual(speech("小红每天大约睡10___？"), "小红每天大约睡10什么？")
        self.assertEqual(service.math_stem(service._qindex["MA-G3S-U1-L01-P1-M1-Q4"]),
                         "秒针从数字12走到数字6，经过了几秒？是6秒，30秒，还是60秒。")
        self.assertEqual(service.speech_stem(service._qindex["MA-G3S-U1-L01-P1-M2-Q4"]),
                         "这句话对吗？钟表滴答一声的时间大约是1秒。")
        for q in service._qindex.values():
            if q["_subject"] != "数学" or q["_book"] != "三年级上册":
                continue
            for text in (service.speech_stem(q), service.speech_hint(q), service.speech_explanation(q)):
                self.assertNotRegex(text, r"_{2,}|[<>=＋]|[A-D][.．、]|屏显|口头|判断对错|[:：]")

class VoiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_manual_review_only(self):
        # 语音提供方在独立的小智服务中。保留流程原码，只替代外部传输和播放。
        audio = ModuleType("core.handle.sendAudioHandle")
        audio.sendAudioMessage = audio.send_tts_message = AsyncMock()
        dto = ModuleType("core.providers.tts.dto.dto")
        dto.SentenceType = object()
        spec = importlib.util.spec_from_file_location("tested_flow", ROOT / "server/tutorFlow.py")
        flow = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {audio.__name__: audio, dto.__name__: dto}):
            spec.loader.exec_module(flow)
        conn = SimpleNamespace(close=AsyncMock(), logger=MagicMock())
        with patch.object(flow, "_post") as post, patch.object(flow, "_speak", new_callable=AsyncMock):
            self.assertFalse(await flow.tutor_wake(conn, "小伴"))
            self.assertTrue(await flow.tutor_wake(conn, "复习"))
            for text in ("我不想复习", "先别开始复习吧", "开始复习吧还有别的事"):
                self.assertFalse(await flow.tutor_handle(conn, text))
            post.assert_not_called()
            post.return_value = {"ok": True, "qid": "q1", "say": "第一句"}
            for text in ("开始复习！", "开始复习吧。"):
                with self.subTest(text=text):
                    post.reset_mock()
                    self.assertTrue(await flow.tutor_handle(conn, text))
                    self.assertEqual(conn.tutor_stage, "review")
                    post.assert_called_once_with("/start", {})
                    self.assertFalse(await flow.tutor_handle(conn, "小伴！"))
                    post.assert_called_with("/reset", {})

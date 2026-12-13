# -*- coding: utf-8 -*-
"""小伴课文复习：听到“开始复习”后读取已选课时，再按知识库逐题复习。

这里直接调用本机 8092 的 xiaoban_service，绕开大模型自由发挥：
题目、提示、讲解都是知识库原文，念什么就是什么，不会出现“第几题·语文”这类标题。
"""

import asyncio
import json
import re
import urllib.request
import uuid

from core.handle.sendAudioHandle import sendAudioMessage, send_tts_message
from core.providers.tts.dto.dto import SentenceType

TAG = __name__
BASE = "http://127.0.0.1:8092/api"

WAKE_WORDS = ("小伴", "小伴小伴", "你好小伴", "小半", "小办")


def _post(path, payload):
    try:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            BASE + path, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}


async def _speak(conn, text):
    """整句合成后一次性下发（和正常对话同样的 opus 编码参数），避免分段/延迟导致没声。"""
    text = (text or "").strip()
    if not text or not conn.tts:
        return
    conn.client_abort = False
    conn.sentence_id = str(uuid.uuid4().hex)
    try:
        audio_bytes = await conn.tts.text_to_speak(text, None)
    except Exception as e:
        conn.logger.bind(tag=TAG).warning(f"tts failed: {e}")
        return
    if not audio_bytes:
        conn.logger.bind(tag=TAG).warning("tts returned empty")
        return
    opus = []
    from core.utils.util import audio_bytes_to_data_stream

    audio_bytes_to_data_stream(
        audio_bytes,
        file_type=getattr(conn.tts, "audio_file_type", "mp3"),
        is_opus=True,
        callback=opus.append,
        sample_rate=conn.sample_rate,
        opus_encoder=getattr(conn.tts, "opus_encoder", None),
    )
    conn.logger.bind(tag=TAG).info(f"tutor speak: {len(opus)} opus packets, {text}")
    if not opus:
        return
    # 必须先发 tts start：设备只有收到 start 才会切到 speaking 并接收音频帧
    await send_tts_message(conn, "start")
    conn.client_is_speaking = True
    await sendAudioMessage(conn, SentenceType.FIRST, opus, text)
    await sendAudioMessage(conn, SentenceType.LAST, [], None)


def _leave_review(conn):
    if getattr(conn, "tutor_stage", None) == "review":
        _post("/reset", {})
    conn.tutor_stage = None


async def tutor_wake(conn, text):
    if text in WAKE_WORDS:
        _leave_review(conn)
    # 兼容旧固件发出的开机复习事件。
    return text == "复习"


async def tutor_handle(conn, text):
    """复习阶段接管对话：确认 / 判分 / 下一题，全部由知识库服务回答"""
    stage = getattr(conn, "tutor_stage", None)
    t = (text or "").strip()
    phrase = re.sub(r"[\s，。、？！,.?!]", "", t)
    if phrase in WAKE_WORDS:
        _leave_review(conn)
        return False
    if not stage:
        if phrase.removesuffix("吧") != "开始复习":
            return False
        out = _post("/start", {})
        if not out.get("ok") or not out.get("qid"):
            conn.tutor_stage = None
            await _speak(conn, out.get("say") or "复习服务暂时没连上，请稍后再说开始复习。")
            return True
        conn.tutor_stage = "review"
        conn.tutor_qid = out.get("qid")
        conn.tutor_answer_mode = out.get("answer_mode")
        await _speak(conn, out.get("say") or "开始复习啦。")
        return True
    if stage == "review":
        if "再说一遍" in t or "没听清" in t or "重复" in t:
            payload = {"text": "再说一遍"}
        elif "下一题" in t or "换一个" in t or "跳过" in t:
            payload = {"text": "下一题"}
        elif "我不会" in t or "不知道" in t or "不会" in t or "好难" in t:
            payload = {"text": "我不会"}
        else:
            payload = {"text": t}
        out = _post("/answer_text", payload)
        done = bool(out.get("done"))
        if done:
            conn.tutor_stage = None
        conn.tutor_qid = out.get("qid")
        if out.get("ok"):
            conn.tutor_answer_mode = out.get("answer_mode")
        await _speak(conn, out.get("say") or "我没听清，再说一次吧。")
        if done:
            await asyncio.sleep(2)
            await conn.close()
        return True
    return False

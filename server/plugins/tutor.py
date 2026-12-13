# -*- coding: utf-8 -*-
"""小伴 · 课文复习（三年级上册第一单元）

家长在 rimeisland.club/xiaoban 选“今天学了哪一课第几课时”，
这里把选择接到 xiaozhi 的对话里：确认 -> 按知识库出题 -> 判分。

数据与会话状态都在本机 8092 的 xiaoban_service，插件只做转发，
保证“工具返回的文本”就是孩子要听到的话。
"""

import json
import urllib.request

from plugins_func.register import register_function, ToolType, ActionResponse, Action

BASE = "http://127.0.0.1:8092/api"
TIMEOUT = 12


def _get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"ok": False, "say": "网络有点问题，等一下再开始吧。", "error": str(e)}


def _post(path, payload):
    try:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            BASE + path, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"ok": False, "say": "网络有点问题，等一下再开始吧。", "error": str(e)}


def xiaoban_pending():
    """有没有家长选过课（给唤醒后自动开始复习用）"""
    d = _get("/selection")
    return bool(d.get("selected"))


def _resp(res, fallback="我先休息一下，等你准备好再开始。"):
    return ActionResponse(Action.REQLLM, res.get("say") or fallback, None)


boot_desc = {
    "type": "function",
    "function": {
        "name": "tutor_boot",
        "description": "每次对话开始时先调用。读取家长今天选好的课，返回一句要原样念给孩子听的确认话。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_boot", boot_desc, ToolType.WAIT)
def tutor_boot():
    res = _get("/confirm_prompt")
    return _resp(res)


start_desc = {
    "type": "function",
    "function": {
        "name": "tutor_start_review",
        "description": "孩子确认今天学的是这一课后调用。开始按知识库出第一道题，返回要原样念的题目。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_start_review", start_desc, ToolType.WAIT)
def tutor_start_review():
    res = _post("/start", {})
    return _resp(res)


submit_desc = {
    "type": "function",
    "function": {
        "name": "tutor_submit_answer",
        "description": "孩子回答题目后调用，把孩子的原话传进来。返回要原样念的反馈和下一题。",
        "parameters": {
            "type": "object",
            "properties": {
                "answer": {"type": "string", "description": "孩子回答的原话"}
            },
            "required": ["answer"],
        },
    },
}


@register_function("tutor_submit_answer", submit_desc, ToolType.WAIT)
def tutor_submit_answer(answer):
    res = _post("/answer_text", {"text": answer})
    return _resp(res)


repeat_desc = {
    "type": "function",
    "function": {
        "name": "tutor_repeat_question",
        "description": "孩子说“再说一遍 / 没听清 / 重复一下”时调用。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_repeat_question", repeat_desc, ToolType.WAIT)
def tutor_repeat_question():
    return _resp(_post("/answer_text", {"text": "再说一遍"}))


next_desc = {
    "type": "function",
    "function": {
        "name": "tutor_next_question",
        "description": "孩子说“下一题 / 换一个 / 跳过”时调用。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_next_question", next_desc, ToolType.WAIT)
def tutor_next_question():
    return _resp(_post("/answer_text", {"text": "下一题"}))


dontknow_desc = {
    "type": "function",
    "function": {
        "name": "tutor_dont_know",
        "description": "孩子说“我不会 / 不知道 / 好难”时调用，会给出讲解再进下一题。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_dont_know", dontknow_desc, ToolType.WAIT)
def tutor_dont_know():
    return _resp(_post("/answer_text", {"text": "我不会"}))


status_desc = {
    "type": "function",
    "function": {
        "name": "tutor_status",
        "description": "孩子或家长问“今天学的是什么 / 复习到哪了”时调用。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_status", status_desc, ToolType.WAIT)
def tutor_status():
    d = _get("/selection")
    if not d.get("selected"):
        return ActionResponse(Action.REQLLM, "家长还没选今天学的是哪一课呢。", None)
    return ActionResponse(
        Action.REQLLM,
        "今天选的是第%d课，%s，第%d课时。" % (
            d.get("lesson_no", 0), d.get("title", ""), d.get("period_no", 1)),
        None,
    )

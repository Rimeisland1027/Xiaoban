# -*- coding: utf-8 -*-
"""小伴复习插件：把 tutor_engine 暴露成 LLM 可调用的工具"""
import os
import sys

from plugins_func.register import register_function, ToolType, ActionResponse, Action

_TUTOR_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ENGINE_DIR = os.path.join(_TUTOR_DIR, 'tutor')
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)

import tutor_engine as te  # noqa: E402

STUDENT_ID = 'default'


def _resp(result):
    text = result.get('text', '')
    return ActionResponse(Action.REQLLM, text, None)


start_desc = {
    "type": "function",
    "function": {
        "name": "tutor_start_review",
        "description": "开始一次复习/预习。学生说“开始复习”“我要复习”“考考我”“预习”时调用。"
                       "返回第一道题，请原样念给学生，不要改编题目。",
        "parameters": {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "学科，例如 数学/语文/英语，可不填"}
            },
            "required": [],
        },
    },
}


@register_function("tutor_start_review", start_desc, ToolType.WAIT)
def tutor_start_review(subject=None):
    return _resp(te.start_review(STUDENT_ID, subject))


submit_desc = {
    "type": "function",
    "function": {
        "name": "tutor_submit_answer",
        "description": "学生回答当前题目后调用，判断对错并给出反馈和下一题。"
                       "只要学生是在回答复习题，就必须调用本工具，不要自己判断对错。"
                       "返回文本请原样念给学生。",
        "parameters": {
            "type": "object",
            "properties": {
                "answer": {"type": "string", "description": "学生的原话答案"}
            },
            "required": ["answer"],
        },
    },
}


@register_function("tutor_submit_answer", submit_desc, ToolType.WAIT)
def tutor_submit_answer(answer):
    return _resp(te.submit_answer(answer, STUDENT_ID))


repeat_desc = {
    "type": "function",
    "function": {
        "name": "tutor_repeat_question",
        "description": "学生说“再说一遍/没听清/重复一下”时调用，重读当前题目。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_repeat_question", repeat_desc, ToolType.WAIT)
def tutor_repeat_question():
    return _resp(te.repeat_question(STUDENT_ID))


next_desc = {
    "type": "function",
    "function": {
        "name": "tutor_next_question",
        "description": "学生说“下一题/换一题/跳过”时调用。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_next_question", next_desc, ToolType.WAIT)
def tutor_next_question(subject=None):
    return _resp(te.next_question(STUDENT_ID, subject))


dontknow_desc = {
    "type": "function",
    "function": {
        "name": "tutor_dont_know",
        "description": "学生说“我不会/不知道/教我”时调用，讲解当前题目并记为薄弱。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_dont_know", dontknow_desc, ToolType.WAIT)
def tutor_dont_know():
    return _resp(te.dont_know(STUDENT_ID))


status_desc = {
    "type": "function",
    "function": {
        "name": "tutor_status",
        "description": "学生问“我学得怎么样/复习进度”时调用，返回学情统计。",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


@register_function("tutor_status", status_desc, ToolType.WAIT)
def tutor_status():
    return _resp(te.status(STUDENT_ID))

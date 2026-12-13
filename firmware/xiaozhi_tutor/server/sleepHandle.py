"""小伴语音会话的休眠入口。"""

import asyncio
import re
import time
import unicodedata

IDLE_SECONDS = 15
GOODBYE = "我先休息啦。"

_ADDRESS = r"(?:(?:你好)?小伴(?:小伴)?[,，、:]?)?"
_POLITE = r"(?:请(?:你)?|麻烦你|劳驾|你|我(?:们)?)?"
_COMMAND = (
    r"(?:"
    # 结束/没事类（含儿化、没啥事）
    r"没(?:有)?(?:什么|别的|其他)?事(?:情|儿)?(?:了|啦)|没(?:别的|其他|啥事|啥事儿)(?:了|啦)?|"
    r"好(?:了)?[,，、]?没(?:事)?(?:了|啦)?|好了没事了|"
    # 不聊了 / 不说了
    r"(?:先|暂时|现在)?(?:不用|不必|不要|别|不)(?:再)?(?:说了|说话|聊了|聊天|回复|回答|理我|陪我了)|"
    r"不聊了|不说了|不再聊了|"
    r"够了|好了|不用了|不需要了|"
    # 休息 / 睡觉（含“睡觉去吧”“去睡觉”“我要睡了”）
    r"(?:可以|那么|那就)?(?:先|现在|暂时)?(?:去)?"
    r"(?:休息(?:一下|一会儿)?|歇(?:着|会儿|一会儿|一下|歇)?|"
    r"睡(?:觉|一会儿|一觉)?|睡(?:觉)?去|去睡(?:觉)?|"
    r"我(?:要|该|先|想)?睡(?:了|觉|觉了)?|该睡(?:了|觉了)?|"
    r"休眠|待命|待机|关机|关掉|关闭|退出|"
    r"挂(?:了|断|电话)?|退下|安静(?:一下|一会儿)?)|"
    # 结束会话
    r"(?:先|现在)?(?:结束|停止|暂停|退出|关闭)(?:这次|当前|本次)?(?:语音)?"
    r"(?:会话|对话|聊天|复习|学习)?|"
    r"(?:进(?:入)?|切(?:到|换到)|转入)(?:睡眠|休眠|待机)(?:状态|模式)?|"
    # 就到这儿 / 先这样
    r"(?:那|好(?:了)?[,，、]?)?(?:今天)?(?:先就|就先|先|就)?(?:到(?:这|这儿|这里)(?:儿|里)?(?:为止)?|这样(?:吧)?|"
    r"到此为止|聊到这(?:儿|里)?)|"
    r"再见|拜拜|拜了|回头见|下次见|回头聊|改天聊|下次再聊|晚安"
    r")"
)
_SLEEP_COMMAND = re.compile(
    _ADDRESS + _POLITE + _COMMAND + r"(?:了|啦|吧|呗|哈|哦|呀|啊|去|去吧|走了)?"
)
_CLAUSE_SPLIT = re.compile(r"[，,、;；。.!！?？\s]+")
_NEGATION = re.compile(
    r"(?:不要|别|不用|不必|先不|再聊|再说|继续聊|不困|不睡|不想睡|什么意思|为什么|怎么|干嘛|干什么)"
)
_NEGATION_EXCEPTIONS = {"不用了", "不需要了", "不聊了", "不说了", "不再聊了"}
_TRAILING_PUNCTUATION = "。.!！?？…~～；;，,、"


def _normalize(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).rstrip(
        _TRAILING_PUNCTUATION
    )


def is_sleep_command(text, configured_commands):
    """整句或任一分句命中休眠口令；兼容 exit_commands 自定义词和“没事儿了，睡觉去吧”这类复合句。"""
    if not isinstance(text, str):
        return False
    phrase = _normalize(text)
    if not phrase:
        return False
    if any(phrase == _normalize(command) for command in configured_commands):
        return True
    for clause in _CLAUSE_SPLIT.split(phrase):
        if not clause:
            continue
        if clause in _NEGATION_EXCEPTIONS:
            return True
        if _NEGATION.search(clause):
            continue
        if _SLEEP_COMMAND.fullmatch(clause) is not None:
            return True
    return False

def goodbye_text(conn):
    """优先从预存提示音缓存随机取一条结束词。"""
    next_prompt = getattr(conn.tts, "next_prompt", None)
    if callable(next_prompt):
        try:
            item = next_prompt("goodbye")
        except Exception as error:
            conn.logger.bind(tag=__name__).warning(f"结束词选择失败: {error}")
            item = None
        if item and item.get("text"):
            return item["text"]
    return GOODBYE


async def enter_sleep(conn, *, goodbye=False):
    """关闭当前语音会话，由设备回到唤醒词监听状态。"""
    if conn.sleep_pending or conn.stop_event.is_set():
        return
    conn.sleep_pending = True
    conn.close_after_chat = True
    conn.tutor_stage = None
    try:
        if goodbye:
            from core.handle.tutorFlow import _speak

            async with asyncio.timeout(8):
                await _speak(conn, goodbye_text(conn))
    except Exception as error:
        conn.logger.bind(tag=__name__).warning(f"休眠提示播放失败: {error}")
    finally:
        if not conn.stop_event.is_set():
            await conn.close()


def waiting_in_tutor_session(conn):
    return getattr(conn, "tutor_stage", None) in ("confirm", "review", "debug")


async def sleep_if_idle(conn):
    if (
        not conn.need_bind
        and not conn.calling
        and not conn.incoming_call
        and not waiting_in_tutor_session(conn)
        and not conn.client_is_speaking
        and not getattr(conn, "tutor_replies_pending", 0)
        and not conn.close_after_chat
        and conn.last_activity_time > 0
        and time.time() * 1000 - conn.last_activity_time >= IDLE_SECONDS * 1000
    ):
        conn.logger.bind(tag=__name__).info("空闲 15 秒，进入休眠")
        await enter_sleep(conn, goodbye=True)
        return True
    return False

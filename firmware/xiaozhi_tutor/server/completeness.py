# -*- coding: utf-8 -*-
"""判断孩子「是不是还没说完」。

只服务英语整句口答：VAD 在句中停顿处触发一次探测，把已收到的半句话转成文本，
由这里判断这句话够不够像一个答完的句子。拿不准一律算「没说完」，宁可多等，
不要抢话——多等的代价由硬上限兜底。

纯本地、零网络、零模型：判完只需微秒级，塞得进 1.2 秒的停顿窗口。
"""

import re

# 以这些词结尾，说明后面还差东西（冠词、介词、连词、物主代词、助动词、虚词）
TRAILING_FUNCTION_WORDS = {
    "a", "an", "the", "some", "any", "no", "every", "each",
    "my", "your", "his", "her", "its", "our", "their", "this", "that", "these", "those",
    "and", "or", "but", "because", "so", "then", "when", "while", "if", "than",
    "to", "of", "in", "on", "at", "with", "for", "from", "about", "into", "over",
    "is", "am", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "have", "has", "had",
    "will", "would", "can", "could", "shall", "should", "may", "might", "must",
    "not", "very", "too", "also", "just", "only", "really",
}

# 这些词单独结尾通常是「还没说完」的思考停顿，但也可能是短答，交给词数兜底
MIN_WORDS = 3          # 少于 3 个词一定不算说完整句
MIN_LATIN_WORDS = 2    # 一个英文词都不够，肯定是没说完


def _english_words(text):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())


def answer_looks_complete(text, answer_mode=None):
    """返回 (是否像说完了一句话, 原因短语)。"""
    raw = (text or "").strip()
    if not raw:
        return False, "没有识别到内容"

    # 只对英语整句口答做判断；其他题型不参与，交给阈值
    if answer_mode != "english":
        return False, "非英语整句题"

    words = _english_words(raw)
    if len(words) < MIN_LATIN_WORDS:
        return False, f"英文词太少({len(words)})"

    if len(words) < MIN_WORDS:
        return False, f"只有 {len(words)} 个词"

    tail = words[-1]
    if tail in TRAILING_FUNCTION_WORDS:
        return False, f"以虚词 {tail!r} 结尾"

    # 句末有标点且不是逗号/冒号，视为说完
    stripped = raw.rstrip()
    if stripped and stripped[-1] in ".!?。！？":
        return True, "句末标点"

    return True, f"{len(words)} 个词，以实词 {tail!r} 结尾"

def strip_command(text, policy):
    raw = text.strip().rstrip("。！？!，,. ")
    for command in policy["commands"]:
        if raw == command or (command.startswith("我") and raw.endswith(command)):
            return raw[:-len(command)].rstrip("。！？!，,. "), True
    return text, False


def turn_complete(text, p):
    raw, submit = strip_command(text, p)
    if submit:
        return True, "submit"
    clean = raw.strip().rstrip("。！？!?. ")
    if re.fullmatch(r'(?:这道题|这题|这一题)?(?:我)?(?:先跳过|跳过|下一题|已经会了|不会|不会做|(?:待会儿?|等会儿?|稍后|晚点|最后)再(?:做|答|背|练))吧?', re.sub(r'[，,\s]', '', clean)):
        return True, "submit"
    # Return early without stripping the request from the transcript.
    if p['kind']=='recite' and re.search(
        r'不会|不知道|忘了|忘记了|背不|想不起|提示|跟读|教我|教教我|带我|太难|好难|不想背|先不背|'
        r'^(?:我会了|我自己背|我试试|再读一遍|再说一遍|跳过|下一题|换一首|暂停复习|结束复习|退出复习)$',
        clean
    ):
        return True, "submit"
    if not clean or clean.endswith(tuple(p['more']) + ("，", ",", "：")):
        return False, "continuation"
    if p['kind']=='english':
        return answer_looks_complete(raw, 'english')
    if p['chars']:
        return len(re.findall('[一-龥]', clean)) >= p['chars'], 'length'
    if p['reason'] and not re.search('因为|所以|由于|说明|看出|表明|理由|[，。；,].{3}',clean):
        return False, 'reason'
    if p['points']:
        if p['kind']=='math':
            return len(re.findall(r'\d+(?:\.\d+)?|[一二三四五六七八九十百千万零两]+',clean))>=p['points'],'numbers'
        items=[]
        for part in re.split('然后|接下来|最后|还有|[、，,；。;]',clean):
            if part.startswith(('不对','说错了','改成')):
                if items: items.pop()
                part=re.sub('^(不对|说错了|改成)','',part)
            if len(part)>1 and part not in items: items.append(part)
        return len(items)>=p['points'], 'points'
    return True,'pause'

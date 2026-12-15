# -*- coding: utf-8 -*-
"""判断孩子「是不是还没说完」。

在停顿时先试转写。这里只判断长度、要点和是否在续说，不参与判分。
不完整时保留原等待上限，续说会由 VAD 取消提前结束。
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


_CONTROL = re.compile(
    r'(?:小伴)?(?:请)?(?:这道题|这题|这一题|这首诗)?(?:我)?(?:也|还是|真的)?'
    r'(?:先跳过|跳过|下一题|下一道题|换一个|已经会了|不会(?:做|背|被|读|答)?|不知道|'
    r'(?:停止|取消|暂停|退出|结束)(?:本次)?复习|不会(?:做|算)?(?:请)?(?:你)?(?:给我)?(?:讲讲|讲解|讲一下)|再说一遍|没听清|重复|从头开始(?:复习)?|'
    r'(?:先跳过)?(?:待会儿?|等会儿?|一会儿?|稍后|晚点|最后)再(?:做|答|背|练))吧?'
)
_RECITE_CONTROL = re.compile(
    r'(?:小伴)?(?:这首诗?|这句)?(?:我)?(?:也|还是|完全|真的)?'
    r'(?:忘记了|忘了|背不出来|背不下去|想不起来|给我一点提示|提示一下|提示|跟读|'
    r'教我背|教教我|带我背|太难了|好难|不想背了|先不背了|会了|自己背|试试|再读一遍|换一首)吧?'
)


def turn_complete(text, p):
    raw, submit = strip_command(text, p)
    if submit:
        return True, "submit"
    clean = raw.strip().rstrip("。！？!?. ")
    if not clean or clean.endswith(("，", ",", "：", ":", "、", "…")):
        return False, "continuation"
    compact = re.sub(r'[，,\s]', '', clean)
    # “不会，是船在向前走……” starts with a negative answer, not a help request.
    if compact == '不会' and p['reason']:
        return False, 'reason'
    # Keep the command itself in the transcript, never match a fragment of a reply.
    if _CONTROL.fullmatch(compact) or p['kind']=='recite' and _RECITE_CONTROL.fullmatch(compact):
        return True, "submit"
    if p['kind'] in ('reading','single'):
        # Readings can themselves be discourse markers, e.g. “还有”.
        return len(re.findall('[一-龥]', clean)) >= (p['chars'] or 1), 'length'
    if p['kind']=='choice' and not p['reason'] and not p['points'] and clean in ('对','不对','错','是','不是'):
        return True,'choice'
    if (clean.endswith(tuple(p['more']) + ('等一下','想一想','想想','没说完','说错了','还有一个','我的答案是',
                  '我觉得','我认为','我选','依据是','理由是','就是说','比如','接着','和','或者','嗯','呃'))
            or re.fullmatch(r'(?:[嗯啊呃额唔哦]+|这个|那个|就是|应该是|我想|让我想一想)',compact)):
        return False, 'continuation'
    if p['kind']=='english':
        return answer_looks_complete(raw, 'english')
    if p['chars']:
        return len(re.findall('[一-龥]', re.sub('[嗯呃额唔]','',clean))) >= p['chars'], 'length'
    if p['reason']:
        # A quoted line can contain several clauses but still lack the reason
        # explicitly requested after a choice.
        explained = re.search('因为|所以|由于|说明|看出|表明|理由|依据|表达了|体现|写出了',clean)
        if not explained and (p['kind']=='choice' or not re.search('[，。；,].{3}',clean)):
            return False, 'reason'
    if p['points']:
        if p['kind']=='math':
            return len(re.findall(r'\d+(?:\.\d+)?|[一二三四五六七八九十百千万零两]+',clean))>=p['points'],'numbers'
        items=[]
        for part in re.split('然后|接下来|最后|还有|以及|和|[、，,；。;]',clean):
            if not part or re.fullmatch('嗯+|呃+|首先|先是|接着|第二个|第三个',part):
                continue
            if part.startswith(('不对','说错了','改成')):
                if items: items.pop()
                part=re.sub('^(不对|说错了|改成)','',part)
            if len(part)>1 and part not in items: items.append(part)
        return len(items)>=p['points'], 'points'
    if p['kind']=='math' and re.search(r'(?:加|减|乘以?|除以?|等于|点|分之|负|[+=×÷-])$',clean):
        return False,'continuation'
    if p['kind']=='open' and len(compact)<3:
        return False,'short'
    return True,'pause'


def silence_deadline(policy, done, reason):
    """Milliseconds since last voice, including time spent transcribing."""
    if done:
        return policy['check'] + (0 if reason=='submit' else policy['grace'])
    if reason=='short':
        return policy['quiet']
    return policy['quiet'] + (2000 if reason=='reason' else policy['extra'])

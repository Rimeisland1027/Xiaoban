#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wake_match.py —— 「小伴」唤醒词判定（服务端 ASR 路线）

背景（对着 server/bi_service_v3.py 的现状看）：
    现在 v3 的唤醒是纯字符串包含匹配 WAKE_WORDS，Paraformer 把“小伴”识别成
    “小半/小办/小瓣/小班/小宝/笑伴/手办/伴伴”都能过，但换成“小伴儿啊”“小 伴”
    “晓伴”“小伴同学你”这类就漏，而且没有正例/负例的量化指标。

本模块把判定升级成“音节级”匹配，不依赖模型训练，服务端直接可用：
    1) 字面关键词（沿用现有词表，做精确命中，最高优先级）
    2) 拼音音节序列：xiao + ban 家族（ban/bang/bao/ben/bian/bai），
       允许同一句里插入语气词（啊/呀/呢/吧/喂），允许重复（小伴小伴）
    3) 兜底：≤4 字且含“伴/半/办/瓣/班/板”等形近同音字

依赖：优先用 pypinyin（服务端 pip install pypinyin）；没有就退化成内置的小词表，
     词表只覆盖 xiao / ban 两个音节的常见同音字，够唤醒判定用。

用法：
    python wake_match.py 小伴小伴
    python wake_match.py --selftest
"""
import sys

# ---------------------------------------------------------------- 词表 / 兜底表
LITERAL_WORDS = (
    '小伴', '小半', '小宝', '小办', '小瓣', '小班', '小笨', '小本', '小辫',
    '手办', '手半', '手伴', '伴伴', '小伴儿', '笑伴', '晓伴', '小畔',
    '小伴同学', '你好小伴', '小伴小伴', '伴学小伴',
)

# 只覆盖 xiao / ban 附近的高频同音字，供没有 pypinyin 的环境使用
_FALLBACK_PINYIN = {
    '小': 'xiao', '晓': 'xiao', '笑': 'xiao', '校': 'xiao', '肖': 'xiao',
    '效': 'xiao', '孝': 'xiao', '消': 'xiao', '销': 'xiao', '萧': 'xiao',
    '硝': 'xiao', '宵': 'xiao', '霄': 'xiao', '哮': 'xiao', '潇': 'xiao',
    '箫': 'xiao', '筱': 'xiao', '嚣': 'xiao',
    '伴': 'ban', '半': 'ban', '办': 'ban', '瓣': 'ban', '班': 'ban',
    '板': 'ban', '版': 'ban', '绊': 'ban', '扮': 'ban', '拌': 'ban',
    '搬': 'ban', '般': 'ban', '颁': 'ban', '斑': 'ban', '阪': 'ban',
    '宝': 'bao', '报': 'bao', '包': 'bao', '抱': 'bao', '保': 'bao',
    '饱': 'bao', '堡': 'bao', '豹': 'bao', '暴': 'bao',
    '帮': 'bang', '棒': 'bang', '绑': 'bang', '榜': 'bang', '膀': 'bang',
    '邦': 'bang', '傍': 'bang', '磅': 'bang', '镑': 'bang',
    '本': 'ben', '笨': 'ben', '奔': 'ben', '苯': 'ben',
    '边': 'bian', '变': 'bian', '辨': 'bian', '辩': 'bian', '遍': 'bian',
    '便': 'bian', '编': 'bian', '扁': 'bian', '鞭': 'bian',
    '白': 'bai', '百': 'bai', '摆': 'bai', '败': 'bai', '拜': 'bai',
    '你': 'ni', '好': 'hao', '同': 'tong', '学': 'xue', '伴': 'ban',
    '啊': 'a', '呀': 'ya', '呢': 'ne', '吧': 'ba', '喂': 'wei', '哦': 'o',
    '嗯': 'en', '哎': 'ai', '诶': 'ei', '吖': 'ya', '啦': 'la', '嘛': 'ma',
}

# “伴”的第二音节容错集合：ASR 最常见的近音误识
BAN_FAMILY = ('ban', 'bang', 'bao', 'ben', 'bian', 'bai')
PARTICLES = ('a', 'ya', 'ne', 'ba', 'wei', 'o', 'en', 'ai', 'ei', 'la', 'ma',
             'de', 'le', 'ya', 'na', 'ha')

_LITERAL_STRIP = ' \t\r\n，。！？、,.!?;；:："\'“”‘’'


def _make_pinyin_fn():
    try:
        from pypinyin import lazy_pinyin, Style  # noqa: F401

        def fn(ch):
            try:
                r = lazy_pinyin(ch, style=Style.NORMAL, errors='ignore')
            except Exception:
                return None
            return r[0].lower() if r else None
        # 自检：确保对“伴/小”给得出音节，否则退回内置表
        if fn('伴') == 'ban' and fn('小') == 'xiao':
            return fn, 'pypinyin'
    except Exception:
        pass

    def fn(ch):
        return _FALLBACK_PINYIN.get(ch)
    return fn, 'builtin'


_py, BACKEND = _make_pinyin_fn()


def syllables(text):
    """返回 [(char, syllable|None), ...]，已去掉标点与空白"""
    out = []
    for ch in text:
        if ch in _LITERAL_STRIP:
            continue
        out.append((ch, _py(ch)))
    return out


def _norm(text):
    return ''.join(ch for ch in (text or '') if ch not in _LITERAL_STRIP)


def is_wake(text, verbose=False):
    """返回 (是否唤醒, 说明)。说明用于串口/日志排查，不影响判定。"""
    t = _norm(text)
    if not t:
        return False, 'empty'

    # 1) 字面关键词
    for w in LITERAL_WORDS:
        if w in t:
            return True, 'literal:%s' % w

    # 2) 音节序列：xiao + ban 家族，中间可夹语气词
    syl = [s for _, s in syllables(t)]
    n = len(syl)
    for i in range(n - 1):
        if syl[i] != 'xiao':
            continue
        j = i + 1
        # 跳过语气词（最多 2 个）
        skipped = 0
        while j < n and syl[j] in PARTICLES and skipped < 2:
            j += 1
            skipped += 1
        if j < n and syl[j] in BAN_FAMILY:
            return True, 'syllable:%s+%s' % (syl[i], syl[j])

    # 3) 短句兜底：≤3 字、最后一个音节落在 ban 家族、且首音节像是叫名字
    #    （"伴读/伴郎/班级/白板/半糖"这类会被正确排除）
    if len(t) <= 3 and syl and syl[-1] in BAN_FAMILY and syl[0] in ('xiao', 'ban', 'shou'):
        return True, 'short-tail'

    if verbose:
        return False, 'miss(syl=%s)' % '/'.join(s or '?' for s in syl)
    return False, 'miss'


# ---------------------------------------------------------------- 自测 / 评估
POSITIVE = [
    '小伴', '小伴小伴', '你好小伴', '小伴同学', '小伴儿', '小伴啊', '喂小伴',
    '小伴，我想问个问题', '晓伴', '小半', '小办', '小瓣', '笑伴', '小班',
    '小宝', '伴伴', '手办', '小本', '小笨', '小 伴', '小伴。', '伴学小伴',
    '那个小伴帮我看下', '小伴呀今天天气怎么样', '小伴你几岁了',
]
NEGATIVE = [
    '', '你好', '小朋友', '小班同学', '半成品', '帮我算一下', '伴读', '班级',
    '半糖去冰', '伴郎', '棒', '本子', '变小', '白板', '包', '旁边',
    '今天学了三字经', '老师再见', '一加一等于几', '小明', '小星星',
    '我想听故事', '关灯', '睡觉了',
]


def selftest():
    tp = [w for w in POSITIVE if is_wake(w)[0]]
    fn = [w for w in POSITIVE if not is_wake(w)[0]]
    fp = [w for w in NEGATIVE if is_wake(w)[0]]
    tn = [w for w in NEGATIVE if not is_wake(w)[0]]
    print('backend      : %s' % BACKEND)
    print('正例 命中    : %d/%d' % (len(tp), len(POSITIVE)))
    if fn:
        print('正例 漏唤醒  : %s' % fn)
    print('负例 正确拒绝: %d/%d' % (len(tn), len(NEGATIVE)))
    if fp:
        print('负例 误唤醒  : %s' % fp)
    print('收紧后（去掉短句兜底）的负例误唤：')
    for w in NEGATIVE:
        t = _norm(w)
        syl = [s for _, s in syllables(t)]
        loose = any(syl[i] == 'xiao' and i + 1 < len(syl) and syl[i + 1] in BAN_FAMILY
                    for i in range(len(syl) - 1))
        if loose and not any(k in t for k in LITERAL_WORDS):
            print('    [音节层] %s' % w)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--selftest':
        selftest()
    elif len(sys.argv) > 1:
        for arg in sys.argv[1:]:
            ok, why = is_wake(arg, verbose=True)
            print('%s  ->  %s  (%s)' % (arg, 'WAKE' if ok else '----', why))
    else:
        selftest()

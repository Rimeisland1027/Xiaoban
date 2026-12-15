"""Short, complete utterances only. A request to return later takes priority."""
import re

_TOPIC = r'(?:小伴)?(?:请)?(?:这(?:一)?道题|这题|这个题|这一题|这首诗|这首)?'
_LATER = r'(?:待会儿?|等会儿?|一会儿?|稍后|晚点儿?|最后|回头)'
_MISSED = r'(?:我(?:刚才|刚刚)?|(?:刚才|刚刚)我?)?没听清楚?'
_REPEAT = re.compile(
    _TOPIC + rf'(?:{_MISSED}|(?:{_MISSED})?(?:请你?|你?(?:能不能|可以|能))?'
    r'(?:再说一遍|再读一遍|再?重复(?:一下|一遍)?)(?:题目|问题|这道题)?)(?:吗|呀|啊)?'
)


def _compact(text):
    return re.sub(r'[\s，。、？！,.?!；;：:]', '', text or '').removesuffix('吧')


def is_repeat(text):
    # Replaying a prompt must preserve the current attempt, even in formal review.
    return bool(_REPEAT.fullmatch(_compact(text)))


def command(text):
    t = _compact(text)
    if re.fullmatch(_TOPIC+r'(?:先跳过|先放一放|先放着)?(?:我)?'+_LATER+r'(?:我)?(?:再)?(?:来)?(?:做|答|回答|练|背|试|复习)(?:这道题|这题)?', t) or re.fullmatch(_TOPIC+r'(?:放到最后|留到最后|先放一放|先放着)', t):
        return 'later'
    if re.fullmatch(_TOPIC+r'(?:我)?(?:已经|早就|都)(?:会做|会背|会|掌握)了|我(?:已经)?会(?:做|背)?这道题了',t):
        return 'known'
    if re.fullmatch(_TOPIC+r'(?:先)?(?:跳过|跳过这道题|跳过这题|换一个|换一题|下一题|下一道题|过一下|不做了|先不背这首|换一首)',t):
        return 'skip'
    if re.fullmatch(_TOPIC+r'(?:我)?(?:也|还是|真的|完全)?(?:不会(?:做|答|读|背|被|了)?|不知道(?:怎么做|怎么答)?|没学会|太难了|好难|给我个提示|提示一下|给个提示|教教我|帮帮我)',t):
        return 'help'
    if re.fullmatch(_TOPIC+r'(?:我)?(?:还是|真的|完全|也)?(?:不会(?:做|算|答)?|没思路|算不出来|不知道怎么做)?'
                    r'(?:请)?(?:你)?(?:能不能|可以)?(?:给我|帮我)?(?:讲讲|讲解|讲一讲|讲一下|教教我|解释一下|怎么做|怎么算)(?:一下|这道题|这题)?(?:吗|呀|啊)?',t):
        return 'help'
    return ''


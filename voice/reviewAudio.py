"""Replay a reviewed recording only on an exact phrase or a known invitation template.

The planner owns title and progress. Never treat free-form model text as a path,
a turn number to commit, or a request to mutate a lesson.
"""
import hashlib
import io
import json
from pathlib import Path
import re
import wave

ROOT = Path(__file__).with_name("invite_audio")


def _load():
    try:
        data = json.loads((ROOT / "manifest.json").read_text("utf8"))
        if data.get("voice") == "xiaoban_v1" and data.get("rate") == 24000:
            return {k: v for k, v in data["clips"].items()
                    if isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)}
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        pass
    return {}


FAST = ROOT.with_name("fast_audio")
CLIPS = _load()
try:
    _extras = json.loads((FAST / "manifest.json").read_text("utf8"))
    FAST_CLIPS = {"fixed:"+t: h for t,h in _extras.items()
                  if isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h)}
except (OSError, ValueError, AttributeError):
    FAST_CLIPS = {}
for _key in CLIPS.keys() & FAST_CLIPS.keys():
    del FAST_CLIPS[_key]
CLIPS.update(FAST_CLIPS)


def fixed_key(text):
    # Punctuation alone may differ when the chat model ends its sentence.
    key = "fixed:" + text.strip()
    if key in CLIPS:
        return key
    if not key.endswith(("？","?")):
        key = key.rstrip("。！!.") + "。"
        if key in CLIPS:
            return key
    return None


def keys(text):
    fixed = fixed_key(text)
    if fixed:
        return (fixed,)
    text = text.removeprefix("你好！")
    m = re.fullmatch(r"今天练《(.+)》，现在开始吗？", text)
    if m:
        return ("title:" + m[1], "new")
    m = re.fullmatch(r"《(.+)》练到第([1-9][0-9]*)题了，要接着练吗？", text)
    if m:
        return ("title:" + m[1], "resume:" + m[2])
    m = re.fullmatch(r"先复习([1-9][0-9]*)道旧题，再练《(.+)》，现在开始吗？", text)
    if m:
        return ("title:" + m[2], "warm:" + m[1])
    m = re.fullmatch(r"今天的[^。！？]+有([1-9][0-9]*)道题可以复习。现在开始吗？", text)
    if m:
        return ("daily:" + m[1],)
    return ()


def _pcm(key):
    digest = CLIPS[key]
    folder = FAST if key in FAST_CLIPS else ROOT
    data = (folder / (digest + ".wav")).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("cache checksum mismatch")
    with wave.open(io.BytesIO(data), "rb") as source:
        if source.getparams()[:3] != (1, 2, 24000):
            raise ValueError("unexpected recording format")
        size = source.getnframes()
        pcm = source.readframes(size)
        if not size or len(pcm) != 2 * size:
            raise ValueError("truncated recording")
        return pcm


def fixed_pcm(text):
    key = fixed_key(text)
    if key:
        try:
            return _pcm(key)
        except (OSError, ValueError, EOFError, KeyError, wave.Error):
            pass
    return None


def recording(text):
    recipe = keys(text)
    if not recipe or not all(k in CLIPS for k in recipe):
        return None
    try:
        # Each packed clip retains 65 ms of margin at both ends. One WAV means
        # one encoder pass and no stop/start event at a sentence boundary.
        audio = bytes(120 * 48).join(_pcm(key) for key in recipe)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as target:
            target.setparams((1, 2, 24000, 0, "NONE", ""))
            target.writeframes(audio)
        return buf.getvalue()
    except (OSError, ValueError, EOFError, KeyError, wave.Error):
        return None

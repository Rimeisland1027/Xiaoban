"""
伴学机器人后端 v3（新服务器 111.170.151.30）
  PCM -> funasr-onnx Paraformer-zh（ModelScope 量化版，16 核上约 66ms/秒音频）
      -> DeepSeek 回答 -> 360x360 1bit 位图
  监听 0.0.0.0:8090（纯 HTTP）

  POST /ask         body=16k/16bit 单声道 PCM -> JSON {asr, reply}
  POST /wakecheck   body=同上                -> JSON {wake, text}
  GET  /frame.bin   最近一次回答的位图（16200B）
  GET  /health
"""

import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
import wave

import numpy as np
from funasr_onnx import Paraformer
from PIL import Image, ImageDraw, ImageFont
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import asyncio
import hashlib
import edge_tts
import miniaudio
from urllib.parse import urlparse, parse_qs

MODEL_DIR = '/opt/banxue/models/paraformer-zh'
LLM_CFG = '/opt/banxue/llm.json'
FRAME = '/opt/banxue/frame.bin'
LATEST = '/opt/banxue/latest.json'
PORT = 8090

W = H = 360
ROW_BYTES = W // 8
FRAME_BYTES = ROW_BYTES * H

TTS_VOICE = 'zh-CN-XiaoxiaoNeural'
# TTS 后端：'edge' = 微软云（音质好、慢）、'local' = sherpa 本地（快、有毛刺）
TTS_BACKEND = os.environ.get('BANXUE_TTS', 'edge')
TTS_GAIN = float(os.environ.get('BANXUE_TTS_GAIN', '1.0'))  # 服务器不再衰减，音量由 ESP 统一控制  # 输出音量系数
TTS_CACHE = {}
TTS_CACHE_MAX = 60


def split_sentences(text, max_len=14, first_len=6):
    """把回答切成短句：标点处切，第一句尽量短，好让声音尽快开始"""
    text = (text or '').replace('\r', '\n')
    parts = []
    cur = ''
    for ch in text:
        _limit = first_len if len(parts) == 0 else max_len
        if ch in '\n':
            if cur.strip():
                parts.append(cur.strip())
            cur = ''
            continue
        cur += ch
        if ch in '。！？；，、,.!?;':
            if cur.strip():
                parts.append(cur.strip())
            cur = ''
        elif len(cur) >= (first_len if len(parts) == 0 else max_len):
            if cur.strip():
                parts.append(cur.strip())
            cur = ''
    if cur.strip():
        parts.append(cur.strip())
    return parts or [text]


_LOCAL_TTS = None
TTS_MODEL_DIR = '/opt/banxue/models/tts-zh'


def get_local_tts():
    """本地中文 TTS（sherpa-onnx VITS），首次调用时加载"""
    global _LOCAL_TTS
    if _LOCAL_TTS is None:
        import sherpa_onnx
        cfg = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=os.path.join(TTS_MODEL_DIR, 'model.onnx'),
                    lexicon=os.path.join(TTS_MODEL_DIR, 'lexicon.txt'),
                    tokens=os.path.join(TTS_MODEL_DIR, 'tokens.txt')),
                num_threads=8, debug=False),
            max_num_sentences=1)
        t0 = time.time()
        _LOCAL_TTS = sherpa_onnx.OfflineTts(cfg)
        sys.stderr.write('local tts loaded %.2fs\n' % (time.time() - t0))
    return _LOCAL_TTS


def declick(arr, thresh=1800, passes=2):
    """去掉 TTS 输出里的孤立尖峰（爆音来源）"""
    a = arr.astype(np.int32)
    for _ in range(passes):
        mid = (a[:-2] + a[2:]) // 2
        dev = a[1:-1] - mid
        bad = np.abs(dev) > thresh
        if not bad.any():
            break
        a[1:-1][bad] = mid[bad]
    return a.astype(np.int16)


def synth_pcm_local(text):
    """本地合成 -> 16k 单声道 16bit PCM"""
    tts = get_local_tts()
    audio = tts.generate(text, sid=0, speed=1.05)
    if len(audio.samples) == 0:
        return b''
    arr = np.clip(np.array(audio.samples, dtype=np.float32) * 32767.0, -32768, 32767).astype(np.int16)
    arr = declick(arr)   # 去毛刺，消除爆音
    # 每句首尾各 15ms 淡入淡出，避免句间拼接出现爆音
    fade = min(240, len(arr) // 4)
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        arr[:fade] = (arr[:fade].astype(np.float32) * ramp).astype(np.int16)
        arr[-fade:] = (arr[-fade:].astype(np.float32) * ramp[::-1]).astype(np.int16)
    if audio.sample_rate != 16000:
        # 简单线性重采样到 16k
        ratio = 16000.0 / audio.sample_rate
        idx = np.arange(int(len(arr) * ratio)) / ratio
        arr = np.interp(idx, np.arange(len(arr)), arr).astype(np.int16)
    return arr.tobytes()


def synth_pcm(text):
    """文字 -> 16k 单声道 16bit PCM（带缓存）"""
    text = (text or '').strip()
    if not text:
        return b''
    key = hashlib.md5(text.encode('utf-8')).hexdigest()
    hit = TTS_CACHE.get(key)
    if hit is not None:
        return hit
    # 本地 TTS（仅在 TTS_BACKEND=local 时启用）
    try:
        pcm = synth_pcm_local(text) if TTS_BACKEND == 'local' else b''
        if pcm:
            if len(TTS_CACHE) >= TTS_CACHE_MAX:
                TTS_CACHE.clear()
            TTS_CACHE[key] = pcm
            sys.stderr.write('tts(local) %d chars -> %.2fs pcm\n' % (len(text), len(pcm) / 32000.0))
            return pcm
    except Exception as exc:
        sys.stderr.write('local tts failed: %s\n' % exc)

    mp3 = os.path.join(tempfile.gettempdir(), 'tts_%s.mp3' % key)

    async def _gen():
        await edge_tts.Communicate(text, TTS_VOICE).save(mp3)

    try:
        asyncio.run(_gen())
        d = miniaudio.decode_file(mp3, output_format=miniaudio.SampleFormat.SIGNED16,
                                  nchannels=1, sample_rate=16000)
        pcm = bytes(d.samples)
        if TTS_GAIN != 1.0 and len(pcm) > 1:
            _a = (np.frombuffer(pcm, dtype=np.int16).astype(np.float32) * TTS_GAIN).astype(np.int16)
            pcm = _a.tobytes()
        if len(TTS_CACHE) >= TTS_CACHE_MAX:
            TTS_CACHE.clear()
        TTS_CACHE[key] = pcm
        sys.stderr.write('tts %d chars -> %.2fs pcm\n' % (len(text), len(pcm) / 32000.0))
        return pcm
    except Exception as exc:
        sys.stderr.write('tts failed: %s\n' % exc)
        return b''
    finally:
        try:
            os.unlink(mp3)
        except OSError:
            pass


WAKE_WORDS = (
    # 目标唤醒词（含常见同音/近音识别偏差）
    '小伴', '小半', '小宝', '小办', '小瓣', '小班', '小笨', '小本', '小辫',
    '手办', '手半', '手伴', '伴伴', '小伴儿', '笑伴',
    # 长一点的说法
    '小伴同学', '你好小伴', '小伴小伴',
)


def is_wake(text):
    t = text.replace(' ', '').replace('，', '').replace('。', '').replace('！', '')
    if not t:
        return False
    for w in WAKE_WORDS:
        if w in t:
            return True
    # 兜底：只有两三个字且含“伴”，基本就是喊它
    if len(t) <= 4 and '伴' in t:
        return True
    return False


SYSTEM_PROMPT = (
    '你是一台小学生伴学机器人，名字叫小伴。用户是小学生，用中文回答。'
    '日常问答：直接回答，简短，不超过 20 个汉字；不要 markdown、不要列点、不要英文。'
    '但如果用户要求“背古诗/背课文/讲故事/念一段”这类需要完整内容的任务，必须完整输出，'
    '背古诗时只输出诗句原文（可带标题），不要作者、朝代、解释、赏析，句间用换行分隔；'
    '不要省略、不要用省略号代替、不要只说一句就停；古诗按原诗完整给出，可用换行分段。'
    '严禁说“你真棒”“太厉害了”“继续加油”“好问题”这类套话，也不要在句尾加鼓励语。'
    '如果没听清或不知道，就直说没听清或不知道。'
    '数字规则：数学计算题的答案必须用阿拉伯数字输出，例如“三加五等于8”；'
    '如果只问答案本身，就直接输出数字，例如“8”。'
)

_lock = threading.Lock()
_model = None


def get_model():
    global _model
    if _model is None:
        t0 = time.time()
        _model = Paraformer(MODEL_DIR, batch_size=1, quantize=True, device_id=-1)
        # 预热：第一次推理会做 onnxruntime 图优化，很慢
        try:
            tmp = os.path.join(tempfile.gettempdir(), 'warmup.wav')
            with wave.open(tmp, 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
                w.writeframes(b'\x00\x00' * 8000)
            _model(tmp, batch_size=1)
            os.unlink(tmp)
        except Exception as exc:
            sys.stderr.write('warmup failed: %s\n' % exc)
        sys.stderr.write('paraformer loaded in %.1fs\n' % (time.time() - t0))
    return _model


def find_font():
    for p in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
              '/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf'):
        if os.path.isfile(p):
            return p
    return None


FONT_PATH = find_font()


def _extract_text(res):
    if not res:
        return ''
    item = res[0]
    if isinstance(item, dict):
        if 'text' in item and item['text']:
            return str(item['text']).strip()
        if 'preds' in item and item['preds']:
            p = item['preds']
            if isinstance(p, (list, tuple)) and len(p) > 0:
                return str(p[0]).strip()
    return str(item)


def transcribe(pcm):
    if len(pcm) < 3200:
        return ''
    path = os.path.join(tempfile.gettempdir(), 'ask.wav')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(pcm)
    model = get_model()
    with _lock:
        res = model(path, batch_size=1)
    text = _extract_text(res)
    for junk in ('[BLANK_AUDIO]', '(音乐)', '(掌声)', '(笑声)'):
        text = text.replace(junk, '')
    return text.strip()


def load_llm():
    try:
        with open(LLM_CFG, encoding='utf-8') as f:
            c = json.load(f)
        return c.get('api_key',''), c.get('api_url','https://api.deepseek.com'), c.get('model','deepseek-chat')
    except Exception as exc:
        sys.stderr.write('llm cfg: %s\n' % exc)
        return '', 'https://api.deepseek.com', 'deepseek-chat'


def ask_llm(text):
    key, base, model = load_llm()
    if not key:
        return '服务器还没配置模型密钥呢。'
    url = base.rstrip('/')
    if not url.endswith('/chat/completions'):
        url += '/chat/completions'
    body = json.dumps({
        'model': model,
        'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                     {'role': 'user', 'content': text}],
        'max_tokens': 200, 'temperature': 0.3, 'stream': False,
    }).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers={
        'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read().decode('utf-8'))
        return d['choices'][0]['message']['content'].strip()
    except Exception as exc:
        sys.stderr.write('llm failed: %s\n' % exc)
        return '网络有点问题，等一下再问我吧。'


def render_bitmap(text):
    """360x360 位图；文字只画在下半区（y>=140），上方留给 ESP32 画表情"""
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_PATH, 26) if FONT_PATH else ImageFont.load_default()
    lines, cur = [], ''
    for ch in text:
        if ch == '\n':
            lines.append(cur); cur = ''; continue
        trial = cur + ch
        if d.textlength(trial, font=font) > W - 24:
            lines.append(cur); cur = ch
        else:
            cur = trial
    if cur:
        lines.append(cur)

    top = 142
    line_h = 32
    y = top + max(6, ((H - top) - len(lines) * line_h) // 2)
    for ln in lines:
        tw = d.textlength(ln, font=font)
        d.text(((W - tw) / 2, y), ln, font=font, fill=255)
        y += line_h

    px = img.load()
    out = bytearray(FRAME_BYTES)
    for row in range(H):
        b = row * ROW_BYTES
        for col in range(W):
            if px[col, row] > 110:
                out[b + (col >> 3)] |= (0x80 >> (col & 7))
    return bytes(out)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def _send(self, code, body, ctype='application/json; charset=utf-8'):
        data = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        p = self.path.split('?')[0]
        if p in ('/health', '/'):
            self._send(200, json.dumps({'ok': True, 'font': bool(FONT_PATH)}))
        elif p == '/tts':
            q = parse_qs(urlparse(self.path).query)
            text = (q.get('text') or [''])[0]
            # edge 合成慢，整段一次生成（分句会更慢）；本地 TTS 才按句流式
            parts = [text] if TTS_BACKEND == 'edge' else split_sentences(text)
            try:
                # 手工写响应头：不写 Content-Length，用 close 结束，方便边生成边发
                self.wfile.write(b'HTTP/1.1 200 OK\r\n')
                self.wfile.write(b'Content-Type: application/octet-stream\r\n')
                self.wfile.write(b'Cache-Control: no-store\r\n')
                self.wfile.write(b'X-Sample-Rate: 16000\r\n')
                self.wfile.write(b'Connection: close\r\n\r\n')
                self.wfile.flush()
                # 开头 300ms 静音：给功放/电源留建立时间，消除起播爆音
                self.wfile.write(b'\x00' * 9600)
                self.wfile.flush()
                t0 = time.time()
                sent_bytes = 0
                csum = 0
                for idx, part in enumerate(parts):
                    pcm = synth_pcm(part)
                    if pcm:
                        self.wfile.write(pcm)
                        self.wfile.flush()
                        sent_bytes += len(pcm)
                        for byte in pcm:
                            csum = (csum + byte) & 0xFFFF
                        if idx == 0:
                            sys.stderr.write('tts first chunk %.0f ms (%d parts)\n'
                                             % ((time.time() - t0) * 1000, len(parts)))
                sys.stderr.write('tts stream done %d B %.2fs checksum %04X\n'
                                 % (sent_bytes, time.time() - t0, csum))
            except (BrokenPipeError, ConnectionResetError):
                sys.stderr.write('tts client gone\n')
            self.close_connection = True
        elif p == '/frame.bin':
            try:
                with open(FRAME, 'rb') as f:
                    self._send(200, f.read(), 'application/octet-stream')
            except FileNotFoundError:
                self._send(404, b'', 'application/octet-stream')
        else:
            self._send(404, json.dumps({'ok': False}))

    def do_POST(self):
        p = self.path.split('?')[0]
        if p not in ('/ask', '/wakecheck'):
            self._send(404, json.dumps({'ok': False}))
            return
        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = 0
        pcm = self.rfile.read(n)
        t0 = time.time()
        text = transcribe(pcm)
        t_asr = time.time() - t0
        sys.stderr.write('asr %.0fms len=%u -> %r\n' % (t_asr*1000, len(pcm), text))
        if p == '/wakecheck':
            wake = is_wake(text)
            self._send(200, json.dumps({'wake': wake, 'text': text, 'asr_ms': int(t_asr*1000)},
                                       ensure_ascii=False))
            return
        reply = ask_llm(text) if text else '我没听清，再说一次吧？'
        frame = render_bitmap(reply)
        tmp = FRAME + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(frame)
        os.replace(tmp, FRAME)
        meta = {'asr': text, 'reply': reply, 'asr_ms': int(t_asr*1000),
                'total_ms': int((time.time()-t0)*1000)}
        with open(LATEST + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False)
        os.replace(LATEST + '.tmp', LATEST)
        sys.stderr.write('total %.2fs reply=%r\n' % (time.time()-t0, reply))
        self._send(200, json.dumps({'ok': True, **meta}, ensure_ascii=False))

    def log_message(self, fmt, *args):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    sys.stderr.write('font=%s model=%s\n' % (FONT_PATH, MODEL_DIR))
    get_model()
    try:
        get_local_tts()
    except Exception as exc:
        sys.stderr.write('local tts unavailable: %s\n' % exc)
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()

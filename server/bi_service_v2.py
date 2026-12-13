"""
伴学机器人后端 v2（新服务器 111.170.151.30）
  录音 PCM -> sherpa-onnx Paraformer-zh 识别 -> DeepSeek 回答 -> 360x360 1bit 位图
  监听 0.0.0.0:8090（纯 HTTP，ESP32 直接用 WiFiClient，省 TLS 时间）

接口
  POST /ask         body = 16k/16bit/单声道 PCM         -> JSON {asr, reply}
  POST /wakecheck   body = 同上                          -> JSON {wake, text}
  GET  /frame.bin   最近一次回答的 360x360 位图（16200B）
  GET  /health
"""

import json
import os
import sys
import threading
import time
import urllib.request
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import sherpa_onnx
from PIL import Image, ImageDraw, ImageFont

MODEL_DIR = '/opt/banxue/models/sherpa-onnx-paraformer-zh-2024-03-09'
LLM_CFG = '/opt/banxue/llm.json'
FRAME = '/opt/banxue/frame.bin'
LATEST = '/opt/banxue/latest.json'
PORT = 8090

W = H = 360
ROW_BYTES = W // 8
FRAME_BYTES = ROW_BYTES * H

WAKE_WORDS = ('小伴', '小半', '小宝', '小办')

SYSTEM_PROMPT = (
    '你是一台小学生伴学机器人，名字叫小伴。用户是小学生，用中文回答。'
    '要求：口语化、简短，不超过 30 个汉字；不要 markdown、不要列点、不要英文。'
    '语气温和，必要时给一点鼓励。'
)

_lock = threading.Lock()
_rec = None


def get_recognizer():
    global _rec
    if _rec is None:
        _rec = sherpa_onnx.OfflineRecognizer.from_paraformer(
            paraformer=os.path.join(MODEL_DIR, 'model.int8.onnx'),
            tokens=os.path.join(MODEL_DIR, 'tokens.txt'),
            num_threads=8, sample_rate=16000, feature_dim=80,
            decoding_method='greedy')
        sys.stderr.write('paraformer loaded\n')
    return _rec


def find_font():
    for p in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
              '/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf',
              '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
              '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'):
        if os.path.isfile(p):
            return p
    return None


FONT_PATH = find_font()


def transcribe(pcm):
    if len(pcm) < 3200:            # < 0.1s
        return ''
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    rec = get_recognizer()
    with _lock:
        s = rec.create_stream()
        s.accept_waveform(16000, samples)
        rec.decode_stream(s)
        return (s.result.text or '').strip()


def load_llm():
    try:
        with open(LLM_CFG, encoding='utf-8') as f:
            c = json.load(f)
        return c.get('api_key', ''), c.get('api_url', 'https://api.deepseek.com'), c.get('model', 'deepseek-chat')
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
        'max_tokens': 200, 'temperature': 0.7, 'stream': False,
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
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_PATH, 24) if FONT_PATH else ImageFont.load_default()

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

    line_h = 30
    y = max(8, (H - len(lines) * line_h) // 2)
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
        elif p == '/frame.bin':
            try:
                with open(FRAME, 'rb') as f:
                    data = f.read()
                self._send(200, data, 'application/octet-stream')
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
        sys.stderr.write('asr %.2fs len=%u -> %r\n' % (t_asr, len(pcm), text))

        if p == '/wakecheck':
            wake = any(w in text for w in WAKE_WORDS)
            self._send(200, json.dumps({'wake': wake, 'text': text, 'ms': int(t_asr * 1000)},
                                       ensure_ascii=False))
            return

        reply = ask_llm(text) if text else '我没听清，再说一次吧？'
        frame = render_bitmap(reply)
        tmp = FRAME + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(frame)
        os.replace(tmp, FRAME)
        meta = {'asr': text, 'reply': reply,
                'asr_ms': int(t_asr * 1000), 'total_ms': int((time.time() - t0) * 1000)}
        with open(LATEST + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False)
        os.replace(LATEST + '.tmp', LATEST)
        sys.stderr.write('total %.2fs reply=%r\n' % (time.time() - t0, reply))
        self._send(200, json.dumps({'ok': True, **meta}, ensure_ascii=False))

    def log_message(self, fmt, *args):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    sys.stderr.write('font=%s model=%s\n' % (FONT_PATH, MODEL_DIR))
    get_recognizer()
    ThreadingHTTPServer(('0.0.0.0', PORT), Handler).serve_forever()

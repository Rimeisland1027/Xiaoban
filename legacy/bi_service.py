"""
伴学机器人后端：录音 -> 本地 whisper.cpp 识别 -> DeepSeek 回答 -> 渲染 360x360 位图 -> 回传
运行：systemd 服务 banxue-bi.service，监听 127.0.0.1:8095，nginx /bi/api/ 反代
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFont

ROOT = '/home/ecs-user/website/public/bi'
FRAME = os.path.join(ROOT, 'frame.bin')
LATEST = os.path.join(ROOT, 'latest.json')
WHISPER_BIN = '/home/ecs-user/whisper.cpp/build/bin/whisper-cli'
WHISPER_MODEL = '/home/ecs-user/whisper.cpp/models/ggml-base.bin'
WHISPER_SERVER = 'http://127.0.0.1:8097/inference'
STORY_CFG = '/home/ecs-user/website/story/config.json'
TOKEN = 'banxue2026'

W = H = 360
ROW_BYTES = W // 8          # 45
FRAME_BYTES = ROW_BYTES * H  # 16200

_lock = threading.Lock()

SYSTEM_PROMPT = (
    '你是一台小学生伴学机器人，名字叫小伴。'
    '用户是小学生，用中文应答。'
    '要求：口语化、简短，不超过 30 个汉字；不要用 markdown、不要列点、不要英文。'
    '语气温和，必要时给一点鼓励。'
)


def load_llm_cfg():
    try:
        with open(STORY_CFG, encoding='utf-8') as f:
            cfg = json.load(f)
        key = cfg.get('api_key') or ''
        base = cfg.get('api_url') or 'https://api.deepseek.com'
        model = cfg.get('model') or 'deepseek-chat'
        return key, base, model
    except Exception as exc:
        sys.stderr.write('load llm cfg failed: %s\n' % exc)
        return '', 'https://api.deepseek.com', 'deepseek-chat'


def find_font():
    cands = [
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf',
        '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
        '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
    ]
    for p in cands:
        if os.path.isfile(p):
            return p
    return None


FONT_PATH = find_font()


def pcm_to_wav(pcm, path):
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm)


def asr(wav_path):
    """优先用常驻 whisper-server（模型只加载一次），失败再退回 CLI"""
    try:
        with open(wav_path, 'rb') as f:
            wav_bytes = f.read()
        boundary = '----banxueboundary7d1a'
        parts = []
        def field(name, value):
            parts.append(('--' + boundary + '\r\n'
                          'Content-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (name, value)).encode('utf-8'))
        def filefield(name, filename, data):
            parts.append(('--' + boundary + '\r\n'
                          'Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                          'Content-Type: audio/wav\r\n\r\n' % (name, filename)).encode('utf-8'))
            parts.append(data)
            parts.append(b'\r\n')
        filefield('file', 'q.wav', wav_bytes)
        field('language', 'zh')
        field('response_format', 'json')
        field('temperature', '0.0')
        parts.append(('--' + boundary + '--\r\n').encode('utf-8'))
        body = b''.join(parts)
        req = urllib.request.Request(WHISPER_SERVER, data=body, headers={
            'Content-Type': 'multipart/form-data; boundary=' + boundary,
        })
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode('utf-8', 'replace'))
        text = (data.get('text') or '').strip()
        for junk in ('[BLANK_AUDIO]', '(音乐)', '(掌声)', '(笑声)', '[ Silence ]', '(silence)'):
            text = text.replace(junk, '')
        return text.strip()
    except Exception as exc:
        sys.stderr.write('whisper-server failed (%s), fallback to CLI\n' % exc)

    base = wav_path[:-4]
    cmd = [WHISPER_BIN, '-m', WHISPER_MODEL, '-l', 'zh', '-nt', '-otxt', '-of', base, '-f', wav_path]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=180)
        if p.returncode != 0:
            sys.stderr.write('whisper rc=%d stderr=%s\n' % (p.returncode, p.stderr[-400:]))
    except Exception as exc:
        sys.stderr.write('whisper exec failed: %s\n' % exc)
        return ''
    txt_path = base + '.txt'
    if not os.path.isfile(txt_path):
        return ''
    with open(txt_path, encoding='utf-8', errors='replace') as f:
        text = f.read().strip()
    for junk in ('[BLANK_AUDIO]', '(音乐)', '(掌声)', '(笑声)', '[ Silence ]', '(silence)'):
        text = text.replace(junk, '')
    return text.strip()


def ask_llm(text):
    key, base, model = load_llm_cfg()
    if not key:
        return '服务器没有配置模型密钥，暂时不能回答。'
    url = base.rstrip('/')
    if not url.endswith('/chat/completions'):
        url = url + '/chat/completions'
    body = json.dumps({
        'model': model,
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': text},
        ],
        'max_tokens': 200,
        'temperature': 0.7,
        'stream': False,
    }).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers={
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + key,
    })
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = json.loads(r.read().decode('utf-8'))
        return data['choices'][0]['message']['content'].strip()
    except Exception as exc:
        sys.stderr.write('llm failed: %s\n' % exc)
        return '网络有点问题，等一下再问我吧。'


def render_bitmap(text):
    """把中文渲染成 360x360 1-bit 位图（白字黑底），返回 16200 字节"""
    img = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(img)
    if FONT_PATH:
        font = ImageFont.truetype(FONT_PATH, 24)
    else:
        font = ImageFont.load_default()

    # 按像素宽度折行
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
    total_h = len(lines) * line_h
    y = max(8, (H - total_h) // 2)
    for ln in lines:
        tw = d.textlength(ln, font=font)
        d.text(((W - tw) / 2, y), ln, font=font, fill=255)
        y += line_h

    px = img.load()
    out = bytearray(FRAME_BYTES)
    for row in range(H):
        base = row * ROW_BYTES
        for col in range(W):
            if px[col, row] > 110:
                out[base + (col >> 3)] |= (0x80 >> (col & 7))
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
        if p == '/health':
            self._send(200, json.dumps({'ok': True}))
        else:
            self._send(404, json.dumps({'ok': False}))

    def do_POST(self):
        p = self.path.split('?')[0]
        if p not in ('/ask', '/text'):
            self._send(404, json.dumps({'ok': False}))
            return

        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = 0
        raw = self.rfile.read(n)

        t_start = time.time()

        if p == '/text':
            text = raw.decode('utf-8', 'replace').strip()
            reply = ask_llm(text) if text else '你说什么？'
            asr_text = text
        else:
            if len(raw) < 4000:
                self._send(200, json.dumps({'ok': False, 'error': 'audio too short'}, ensure_ascii=False))
                return
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
                wav_path = f.name
            pcm_to_wav(raw, wav_path)
            t_asr = time.time()
            with _lock:
                asr_text = asr(wav_path)
            try:
                os.unlink(wav_path)
                os.unlink(wav_path[:-4] + '.txt')
            except OSError:
                pass
            sys.stderr.write('asr %.1fs -> %r\n' % (time.time() - t_asr, asr_text))
            if not asr_text:
                reply = '我没听清，可以再说一次吗？'
            else:
                reply = ask_llm(asr_text)

        frame = render_bitmap(reply)
        os.makedirs(ROOT, exist_ok=True)
        tmp = FRAME + '.tmp'
        with open(tmp, 'wb') as f:
            f.write(frame)
        os.replace(tmp, FRAME)
        meta = {'asr': asr_text, 'reply': reply, 'ms': int((time.time() - t_start) * 1000),
                'ts': int(time.time())}
        with open(LATEST + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False)
        os.replace(LATEST + '.tmp', LATEST)

        self._send(200, json.dumps({'ok': True, 'asr': asr_text, 'reply': reply,
                                    'ms': meta['ms'], 'frame_bytes': len(frame)},
                                   ensure_ascii=False))

    def log_message(self, fmt, *args):
        sys.stderr.write('%s - %s\n' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    os.makedirs(ROOT, exist_ok=True)
    sys.stderr.write('font=%s whisper=%s\n' % (FONT_PATH, WHISPER_BIN))
    ThreadingHTTPServer(('127.0.0.1', 8095), Handler).serve_forever()

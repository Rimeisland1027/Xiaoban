import asyncio
import audioop
import io
import json
import random
import re
import threading
import wave
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

try:
    from core.handle import reviewAudio
except ImportError:
    # Without the reviewed cache every phrase is synthesized live.
    reviewAudio = None
from core.providers.tts.base import TTSProviderBase, MarkdownCleaner, SentenceType

_inference = threading.Lock()

# CosyVoice sends mono 24 kHz signed 16-bit PCM. Only live HTTP streams
# start with two 60 ms blocks of digital silence. Keep downloaded WAVs and
# approved recordings unchanged, including any leading pause in those clips.
_BYTES_MS = 48
_HTTP_BLOCK = 60 * _BYTES_MS
_ZERO_BLOCK = bytes(_HTTP_BLOCK)
_LEAD_MARGIN = 75 * _BYTES_MS
_LEAD_LIMIT = 420 * _BYTES_MS
_WINDOW = 5 * _BYTES_MS


def _shorten_lead(blocks):
    """Remove only the quiet onset of a live utterance; never gate inside speech."""
    blocks = iter(blocks)
    first = next(blocks, None)
    if first is None:
        return
    if first != _ZERO_BLOCK:
        yield first
        yield from blocks
        return
    second = next(blocks, None)
    if second != _ZERO_BLOCK:
        yield first
        if second is not None:
            yield second
        yield from blocks
        return
    head = bytearray(first + second)
    for block in blocks:
        for pos in range(0, len(block), _WINDOW):
            frame = block[pos:pos + _WINDOW]
            # Stop at the first signal above -60 dBFS, even for a weak consonant.
            if len(head) >= _LEAD_LIMIT or audioop.max(frame, 2) > 32:
                yield bytes(head[-_LEAD_MARGIN:]) + block[pos:]
                yield from blocks
                return
            head.extend(frame)
    yield bytes(head)


class TTSProvider(TTSProviderBase):
    def __init__(self, config, delete_audio_file):
        super().__init__(config, delete_audio_file)
        root = Path(config["cache_root"])
        self.questions = root / "xiaoban_question_audio_v1"
        self.index = json.loads((self.questions / "manifest.json").read_text("utf-8"))
        self.prompts = root / "xiaoban_system_audio_v1"
        self.fixed = {}
        self.prompt_pools = {}
        self._load_prompt_cache()
        self.endpoint = config["url"]

    def _load_prompt_cache(self):
        """Load pre-stored system prompts (wake / review_start / goodbye)."""
        manifest_path = self.prompts / "manifest.json"
        if not manifest_path.is_file():
            return
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for kind, items in (manifest.get("categories") or {}).items():
            pool = []
            for item in items:
                path = self.prompts / item["file"]
                if not path.is_file():
                    continue
                pool.append({"text": item["text"], "path": path, "duration": item.get("duration")})
                self.fixed[item["text"]] = path
            if pool:
                self.prompt_pools[kind] = pool

    def next_prompt(self, kind):
        """Pick a random pre-stored prompt; returns a helloHandle-compatible dict."""
        pool = self.prompt_pools.get(kind) or []
        if not pool:
            return None
        item = random.choice(pool)
        return {"text": item["text"], "file_path": str(item["path"]), "time": 0}

    async def tutor_audio(self, qid, text):
        row = self.index.get(qid)
        if row and text.strip() in (row["original_spoken_text"], row["spoken_text"], row["raw_stem"]):
            path = self.questions / row["file"]
            if path.is_file():
                return await asyncio.to_thread(path.read_bytes)
            text = row["spoken_text"]
        return await self.text_to_speak(text, None)

    def _request_pcm(self, text, mode, speaker=None):
        body = dict(text=text, mode=mode, style="sentence")
        if speaker:
            body["speaker"] = speaker
        req = Request(self.endpoint, json.dumps(body, ensure_ascii=False).encode("utf-8"),
                      {"Content-Type": "application/json"})
        with build_opener(ProxyHandler({})).open(req, timeout=25) as response:
            block = response.read(_HTTP_BLOCK)
            if not block or block.startswith(b"RIFF"):
                raise ValueError("Expected raw PCM from CosyVoice3")
            while block:
                yield block
                block = response.read(_HTTP_BLOCK)

    def pcm(self, text, speaker=None):
        if reviewAudio is not None and (not speaker or speaker == "xiaoban_v1"):
            pcm = reviewAudio.fixed_pcm(text)
            if pcm is not None:
                yield pcm
                return
        path = self.fixed.get(text.strip())
        if path and path.is_file():
            with wave.open(str(path)) as source:
                yield source.readframes(source.getnframes())
            return
        if not _inference.acquire(timeout=25):
            raise TimeoutError("CosyVoice3 queue timeout")
        try:
            if speaker:
                yield from self._request_pcm(text, "zh", speaker)
                return
            parts = re.split(r"([A-Za-z]+(?:[ ’'-]+[A-Za-z]+)*)", text)
            spoken = False
            for part in parts:
                if not re.search(r"\w", part):
                    continue
                if spoken:
                    yield bytes(3840)
                mode = "en" if part[0].isascii() and part[0].isalpha() else "zh"
                yield from self._request_pcm(part, mode)
                spoken = True
        finally:
            _inference.release()

    def stream_pcm(self, text, speaker=None):
        return _shorten_lead(self.pcm(text, speaker))

    def wav(self, text, speaker=None):
        output = io.BytesIO()
        with wave.open(output, "wb") as dest:
            dest.setparams((1, 2, 24000, 0, "NONE", ""))
            for block in self.pcm(text, speaker):
                dest.writeframesraw(block)
        return output.getvalue()

    def sixth_grade_params(self, text, answer_mode):
        names = {"Chen Jie": "陈洁", "Mike": "迈克", "Sarah": "萨拉", "John": "约翰"}
        sections = re.split(r'(“[^”]*”|‘[^’]*’|"[^"]*")', text)
        for index in range(0, len(sections), 2):
            if re.search(r"[\u3400-\u9fff]", sections[index]):
                for name, replacement in names.items():
                    sections[index] = re.sub(r"\b" + name + r"\b", replacement, sections[index])
        text = re.sub(r"\s*\n+\s*", "，", "".join(sections))
        text = re.sub(r"[ \t]+", " ", text).strip()
        text = re.sub(r"，{2,}", "，", text)
        bilingual = answer_mode == "english" or re.search(r"[A-Za-z]", text)
        speaker = "xiaoban_bilingual_v1" if bilingual else "xiaoban_v1"
        return text, speaker

    async def sixth_grade_audio(self, text, answer_mode):
        text, speaker = self.sixth_grade_params(text, answer_mode)
        return await asyncio.to_thread(self.wav, text, speaker)

    async def text_to_speak(self, text, output_file):
        data = await asyncio.to_thread(self.wav, text)
        if output_file:
            Path(output_file).parent.mkdir(parents=True, exist_ok=True)
            Path(output_file).write_bytes(data)
        else:
            return data

    def to_tts_stream(self, text, opus_handler=None):
        state = None
        first = True
        sid = getattr(self, "current_sentence_id", None)
        spoken = MarkdownCleaner.clean_markdown(text)
        # One mixed-voice inference retains the English words and the return
        # to Chinese. Choose the speaker anew for each conversational segment.
        mixed = re.search(r"[A-Za-z]", spoken) and re.search(r"[\u3400-\u9fff]", spoken)
        speaker = None
        if mixed and not (reviewAudio and reviewAudio.fixed_key(spoken)):
            speaker = "xiaoban_bilingual_v1"
        for block in self.stream_pcm(spoken, speaker):
            if self.conn.client_abort or self.conn.stop_event.is_set():
                return
            if first:
                self.tts_audio_queue.put((SentenceType.FIRST, None, text, sid))
                first = False
            pcm, state = audioop.ratecv(block, 2, 1, 24000, self.conn.sample_rate, state)
            self.opus_encoder.encode_pcm_to_opus_stream(pcm, False, opus_handler)
        self.opus_encoder.encode_pcm_to_opus_stream(b"", True, opus_handler)

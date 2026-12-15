"""Voice-only lookahead. No cursor changes or user recordings; only queue stems are kept."""
import asyncio
import io
import re
import threading
import wave
from collections import OrderedDict
from types import SimpleNamespace

# Cache recent lesson audio across reconnects. Never retain replies from children or LLMs.
_recent = OrderedDict()
_LIMIT = 32 * 1024 * 1024


def key(meta):
    return tuple(meta.get(k) or '' for k in ('qid','say','book','answer_mode'))


def retain(k, data):
    if not data or len(data)>_LIMIT or not data.startswith(b'RIFF'):
        return
    _recent[k]=data
    _recent.move_to_end(k)
    while sum(map(len,_recent.values()))>_LIMIT:
        _recent.popitem(last=False)


def prepare(conn, meta, synth):
    """Run once the current utterance is queued, before it finishes playing."""
    if not meta or not meta.get('qid') or not meta.get('say') or not getattr(conn,'tts',None):
        return
    k=key(meta)
    if k in _recent:
        return
    prev=getattr(conn,'prepared_stem',None)
    if prev and not prev[1].done():
        return  # Never build a backlog of speculative GPU requests.
    snapshot=SimpleNamespace(tts=conn.tts,tutor_qid=k[0],tutor_book=k[2],
        tutor_answer_mode=k[3],logger=conn.logger)
    async def run():
        try:
            data=await synth(snapshot,k[1],30)
            retain(k,data)
            return data
        except Exception as exc:
            snapshot.logger.bind(tag=__name__).warning(f"prefetch skipped: {type(exc).__name__}")
            return None
    conn.prepared_stem=(k,asyncio.create_task(run()))


async def prepared(conn, text):
    k=(conn.tutor_qid,text,conn.tutor_book or '',conn.tutor_answer_mode or '')
    if k in _recent:
        _recent.move_to_end(k)
        return _recent[k]
    prev=getattr(conn,'prepared_stem',None)
    if prev and prev[0]==k:
        return await asyncio.shield(prev[1])
    return None


def spoken(text, stem, grade):
    """Keep the original question and corrections; shorten only routine transitions."""
    if not stem or not text.endswith(stem):
        return text
    intro=text[:-len(stem)].strip()
    if not intro:
        return text
    if grade=='good':
        # Preserve transitions such as '这道题再练一次' and exact short streaks.
        m=re.fullmatch(r'连续答对([0-9]+)题，真棒！',intro)
        if m and int(m[1])>11:
            intro='连续答对，真棒！'
        elif intro.startswith(('你答对了：','答对了：','你答对了，')):
            extra=next((s for s in ('热身结束，开始新课。','这道题再练一次。','现在来做刚才留的题。') if intro.endswith(s)), '')
            intro='答对了。'+extra
    elif not grade:
        if re.fullmatch('接着练第[0-9]+题。',intro):
            intro='好，我们接着练。'
        elif re.fullmatch('这节课有[0-9]+道题。|这轮练[0-9]+道题。',intro):
            intro='好，我们开始。'
        elif re.fullmatch('先复习[0-9]+道旧题，再练新课。',intro):
            intro='先复习旧题，再练新课。'
    return intro+' '+stem


def wav(pcm):
    data=io.BytesIO()
    with wave.open(data,'wb') as w:
        w.setparams((1,2,24000,0,'NONE',''))
        w.writeframes(pcm)
    return data.getvalue()


def initial(data):
    """Encode the first 180 ms immediately. Cut on a 60 ms Opus frame boundary."""
    if data and data.startswith(b'RIFF') and len(data)>18000:
        with wave.open(io.BytesIO(data),'rb') as w:
            if w.getparams()[:3]==(1,2,24000):
                yield wav(w.readframes(4320))
                yield wav(w.readframes(w.getnframes()))
                return
    yield data


async def stream(tts,text,speaker):
    """Forward whole Opus-frame multiples while the local engine generates the rest."""
    loop=asyncio.get_running_loop()
    queue=asyncio.Queue()
    stop=threading.Event()
    def put(item):
        if not stop.is_set():
            loop.call_soon_threadsafe(queue.put_nowait,item)
    def produce():
        try:
            buf=bytearray()
            size=2880*3
            for part in tts.stream_pcm(text,speaker):
                if stop.is_set():
                    return
                buf.extend(part)
                while len(buf)>=size:
                    put(wav(bytes(buf[:size])))
                    del buf[:size]
                    size=2880*10
            if buf:
                put(wav(bytes(buf)))
        except Exception as exc:
            put(exc)
        finally:
            put(None)
    worker=loop.run_in_executor(None,produce)
    try:
        while True:
            item=await queue.get()
            if item is None:
                break
            if isinstance(item,Exception):
                raise item
            yield item
        await worker
    finally:
        stop.set()

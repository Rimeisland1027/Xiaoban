import asyncio
import importlib.util
import io
import sys
import unittest
import wave
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import xiaoban_service as service
from test_paths import first_existing, source_file, voice_dir, voice_module


class ReadingHints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        service.load_kb()
        sender=ModuleType("core.handle.sendAudioHandle")
        sender.sendAudioMessage=None
        dto=ModuleType("core.providers.tts.dto.dto")
        dto.SentenceType=object()
        src=voice_module("tutorFlow.py")
        spec=importlib.util.spec_from_file_location("reading_flow",src)
        cls.flow=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{sender.__name__:sender,dto.__name__:dto}):
            spec.loader.exec_module(cls.flow)

    def test_reading_cache(self):
        if not (voice_dir()/'reading_hints').is_dir():
            self.skipTest('reading hint cache is not part of the repository')
        seen=set()
        for q in service._qindex.values():
            items=service.reading_items(q)
            if not items:continue
            text=service.reading_answer_say(items)
            words=list(dict.fromkeys(w for w,_,_ in items))
            self.assertEqual(self.flow._plain(text),'正确的读音是：'+'，'.join(words)+'。')
            self.assertEqual(service.judge_reading(items,'，'.join(words)),'good',q['qid'])
            if len(items)>1:
                self.assertEqual(service.question_policy(q,items)['chars'],sum(map(len,words)))
            if text in seen:continue
            seen.add(text)
            data=self.flow._hint_audio(text)
            self.assertIsNotNone(data,q['qid'])
            with wave.open(io.BytesIO(data)) as wav:
                self.assertEqual((wav.getnchannels(),wav.getsampwidth(),wav.getframerate()),(1,2,24000))
                self.assertGreater(wav.getnframes(),24000)
        self.assertGreaterEqual(len(seen),280)

    def test_feedback_parts(self):
        voice=self.flow
        text=service.reading_answer_say((('剔出','剔','tī'),('奄奄待毙','毙','bì')))
        self.assertEqual(list(voice._hint_parts([text+' 这道题再练一次。','下一题。'])),[text,'这道题再练一次。','下一题。'])
        if (voice_dir()/'reading_hints').is_dir():
            self.assertTrue(asyncio.run(voice._synthesize(SimpleNamespace(),text,1)).startswith(b'RIFF'))
        self.assertNotIn('[',voice._plain(text))
        self.assertIsNone(voice._hint_audio('正确的读音是：临时题目。'))

    def test_word_targets(self):
        self.assertEqual(service.judge_reading_hanzi('徘徊','徘徊','pái huái','排怀'),'good')
        self.assertEqual(service.judge_reading_hanzi('徘徊','徘徊','pái huái','排花'),'weak')

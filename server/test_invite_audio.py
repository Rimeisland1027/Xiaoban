from pathlib import Path
import asyncio
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import xiaoban_service as tutor
from test_paths import first_existing, source_file, voice_dir, voice_module


SOURCE=voice_dir()


def module(name):
    spec=importlib.util.spec_from_file_location('test_'+name,SOURCE/(name+'.py'))
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class CachedReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (SOURCE/'invite_audio').is_dir():
            raise unittest.SkipTest('invite audio cache is not part of the repository')
        tutor.load_kb()
        cls.cache=module('reviewAudio')

    def test_full_catalogue(self):
        c=self.cache
        for lesson in tutor._lessons:
            title=lesson['title']
            with self.subTest(title=title):
                self.assertTrue(c.recording(f'你好！今天练《{title}》，现在开始吗？'))
                for n in range(1,6):
                    self.assertTrue(c.recording(f'你好！先复习{n}道旧题，再练《{title}》，现在开始吗？'))
                for period in lesson['periods']:
                    count=sum(len(m['questions']) for m in period['modules'])
                    for n in range(1,2*count+6):
                        recipe=c.keys(f'你好！《{title}》练到第{n}题了，要接着练吗？')
                        self.assertEqual(recipe,('title:'+title,'resume:'+str(n)))
                        self.assertTrue(all(k in c.CLIPS for k in recipe))
        for key in c.CLIPS:
            self.assertTrue(c._pcm(key))
        for n in range(1,6):
            self.assertTrue(c.recording(f'你好！今天的数学、语文有{n}道题可以复习。现在开始吗？'))

    def test_single_stream(self):
        c=self.cache
        title='古诗三首（寒食、迢迢牵牛星、十五夜望月）'
        text=f'你好！《{title}》练到第16题了，要接着练吗？'
        keys=c.keys(text)
        self.assertEqual(keys,('title:'+title,'resume:16'))
        with wave.open(io.BytesIO(c.recording(text)),'rb') as f:
            self.assertEqual(f.getparams()[:3],(1,2,24000))
            self.assertEqual(f.readframes(f.getnframes()),c._pcm(keys[0])+bytes(5760)+c._pcm(keys[1]))
        self.assertIsNone(c.recording(text.replace('16','999')))
        self.assertIsNone(c.recording(text.replace(title,'临时新课')))
        self.assertIsNone(c.recording(text+'不要接着练。'))

    def test_broken_or_unknown_entire_fallback(self):
        c=self.cache
        text='你好！今天练《古诗三首》，现在开始吗？'
        with tempfile.TemporaryDirectory() as tmp,patch.object(c,'ROOT',Path(tmp)):
            self.assertIsNone(c.recording(text))
            (Path(tmp)/(c.CLIPS['new']+'.wav')).write_bytes(b'RIFF'+bytes(100))
            self.assertIsNone(c.recording(text))
            (Path(tmp)/'manifest.json').write_text('not JSON')
            self.assertEqual(c._load(),{})
        with patch.dict(sys.modules,{'core.handle.sendAudioHandle':MagicMock(),'core.providers.tts.dto.dto':MagicMock()}):
            flow=module('tutorFlow')
        flow.reviewAudio=c
        tts=SimpleNamespace(text_to_speak=AsyncMock(return_value=b'live'))
        conn=SimpleNamespace(logger=MagicMock(),tts=tts)
        self.assertTrue(asyncio.run(flow._synthesize(conn,text,2)).startswith(b'RIFF'))
        tts.text_to_speak.assert_not_awaited()
        with patch.object(c,'CLIPS',{'title:古诗三首':c.CLIPS['title:古诗三首']}):
            self.assertEqual(asyncio.run(flow._synthesize(conn,text,2)),b'live')
            tts.text_to_speak.assert_awaited_once_with(text,None)

    def test_fixed_chat_audio_and_misses(self):
        c=self.cache
        with patch.dict(sys.modules,{'core.handle':SimpleNamespace(reviewAudio=c),
                   'core.providers.tts.base':SimpleNamespace(TTSProviderBase=object,MarkdownCleaner=None,SentenceType=None)}):
            provider=module('cosyvoice3_local').TTSProvider
        tts=object.__new__(provider)
        tts.fixed={}
        tts._request_pcm=MagicMock(return_value=[b'live'])
        self.assertEqual(b''.join(tts.pcm('答对了！')),c._pcm('fixed:答对了。'))
        tts._request_pcm.assert_not_called()
        for text in ['答对了？','还没答对了。','答对了。你是怎么想的？','今天的天气很好。']:
            self.assertEqual(b''.join(tts.pcm(text)),b'live')
        self.assertEqual(b''.join(tts.pcm('答对了。','xiaoban_bilingual_v1')),b'live')

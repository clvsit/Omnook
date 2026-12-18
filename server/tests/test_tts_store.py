import os
import tempfile
import unittest
from datetime import datetime

from services.tts_store import build_tts_result


class TtsStoreTests(unittest.TestCase):
    def test_persist_false_keeps_the_clip_out_of_the_audio_library(self):
        with tempfile.TemporaryDirectory() as directory:
            payload = build_tts_result(
                text='你好，这是一段朗读。',
                language='Chinese',
                speaker='Vivian',
                instruct='平稳地朗读',
                wav_bytes=b'RIFFxxxx',
                persist=False,
                storage_dir=directory,
                stem='speech',
                now=datetime(2026, 11, 26, 8, 1, 2),
            )
            self.assertEqual(os.listdir(directory), [])
            self.assertEqual(payload['filename'], '')
            self.assertEqual(payload['url'], '')
            self.assertTrue(payload['audioData'].startswith('data:audio/wav;base64,'))
            self.assertEqual(payload['speaker'], 'Vivian')
            self.assertEqual(payload['fullText'], '你好，这是一段朗读。')

    def test_persist_true_writes_one_wav(self):
        with tempfile.TemporaryDirectory() as directory:
            payload = build_tts_result(
                text='Hello there',
                language='English',
                speaker='Ryan',
                instruct='',
                wav_bytes=b'wav-bytes',
                persist=True,
                storage_dir=directory,
                stem='Hello_there',
                now=datetime(2026, 11, 26, 8, 1, 2),
            )
            self.assertEqual(os.listdir(directory), ['tts_1126_080102_Hello_there.wav'])
            self.assertEqual(payload['url'], '/api/audio/tts_1126_080102_Hello_there.wav')
            with open(os.path.join(directory, payload['filename']), 'rb') as handle:
                self.assertEqual(handle.read(), b'wav-bytes')


if __name__ == '__main__':
    unittest.main()

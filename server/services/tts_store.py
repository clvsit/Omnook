"""Build a TTS generate response, optionally keeping the wav on disk."""

import base64
import os
from datetime import datetime


def build_tts_result(*, text, language, speaker, instruct, wav_bytes, persist, storage_dir, stem, now=None):
    """Return the JSON payload for one generated clip.

    persist=False keeps the clip in the response only, so article narration
    does not fill the voice tool's audio library.
    """
    moment = now or datetime.now()
    timestamp = moment.strftime('%m%d_%H%M%S')
    filename = ''
    url = ''
    if persist:
        filename = f'tts_{timestamp}_{stem}.wav'
        os.makedirs(storage_dir, exist_ok=True)
        with open(os.path.join(storage_dir, filename), 'wb') as handle:
            handle.write(wav_bytes)
        url = f'/api/audio/{filename}'
    preview = text[:50] + ('...' if len(text) > 50 else '')
    return {
        'id': timestamp,
        'filename': filename,
        'name': f'语音_{timestamp}',
        'text': preview,
        'fullText': text,
        'language': language,
        'speaker': speaker,
        'instruct': instruct,
        'url': url,
        'audioData': f'data:audio/wav;base64,{base64.b64encode(wav_bytes).decode("ascii")}',
        'createdAt': moment.isoformat(),
    }

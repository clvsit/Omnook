import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import video_probe


def _completed(payload, code=0, stderr=""):
    return subprocess.CompletedProcess(
        ["ffprobe"],
        code,
        stdout=json.dumps(payload),
        stderr=stderr,
    )


class VideoProbeTests(unittest.TestCase):
    def test_landscape_and_rotation_and_missing_stream(self):
        landscape = {
            "streams": [{
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "codec_name": "h264",
                "avg_frame_rate": "24/1",
            }],
            "format": {"duration": "3.5", "bit_rate": "1000", "format_name": "mov,mp4"},
        }
        with patch("services.video_probe.subprocess.run", return_value=_completed(landscape)) as run:
            item = video_probe.probe_video(Path("wide.mp4"))
        self.assertEqual(run.call_args.args[0][0], "ffprobe")
        self.assertEqual(item["orientation"], "landscape")
        self.assertEqual(item["orientationLabel"], "横屏")
        self.assertEqual(item["displayWidth"], 1920)
        self.assertEqual(item["duration"], 3.5)

        rotated = {
            "streams": [{
                "codec_type": "video",
                "width": 1920,
                "height": 1080,
                "side_data_list": [{"rotation": 90}],
            }],
            "format": {},
        }
        with patch("services.video_probe.subprocess.run", return_value=_completed(rotated)):
            turned = video_probe.probe_video(Path("tall.mp4"), 45)
        self.assertEqual(turned["displayWidth"], 1080)
        self.assertEqual(turned["displayHeight"], 1920)
        self.assertEqual(turned["orientation"], "portrait")
        self.assertEqual(turned["rotation"], 90)

        audio_only = {"streams": [{"codec_type": "audio", "codec_name": "aac"}], "format": {}}
        with patch("services.video_probe.subprocess.run", return_value=_completed(audio_only)):
            with self.assertRaises(RuntimeError) as caught:
                video_probe.probe_video(Path("silent.mp4"))
        self.assertIn("没有视频流", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

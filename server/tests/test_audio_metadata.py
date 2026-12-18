from io import BytesIO
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import audio


class AudioMetadataTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp_path = Path(folder.name)
        info = tmp_path / "info.json"
        self.enterContext(patch.object(audio, "AUDIO_DIR", tmp_path))
        self.enterContext(patch.object(audio, "AUDIO_INFO_FILE", info))
        self.root = tmp_path

    def test_upload(self):
        name = "【作者】示例 1.MP3"
        track = audio.upload_audio(name, BytesIO(b"sample"))
        self.assertEqual(track["title"], name)
        self.assertEqual(track["author"], "作者")
        self.assertEqual(audio.read_audio_info()["audios"], [track])
        with self.assertRaises(FileExistsError):
            audio.upload_audio(name, BytesIO(b"other"))
        self.assertEqual((self.root / name).read_bytes(), b"sample")

    def test_listening_across_clients(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.audio import router
        from services.home import _continue_audio
        app = FastAPI()
        app.include_router(router)
        first, second = TestClient(app), TestClient(app)
        url = "/api/audio/listening"
        name = "example.mp3"
        audio.upload_audio(name, BytesIO(b"sample"))
        position = dict(time=17.5, duration=120)
        self.assertEqual(first.put(url, json=dict(fileName=name, favorite=True)).status_code, 200)
        self.assertEqual(second.put(url, json=dict(fileName=name, resume=position)).status_code, 200)
        audio.update_play_info(name, last_played="2026-12-16T12:00:00")
        audio.scan_and_update()
        state = first.get(url).json()
        self.assertEqual(state["favorites"], [name])
        self.assertEqual(state["progress"][name], position)
        self.assertEqual(_continue_audio()["resume"], position)
        self.assertEqual(second.get(url, params={"revision": state["revision"]}).json(), {"revision": state["revision"]})
        zero = dict(time=0, duration=120)
        self.assertEqual(second.put(url, json=dict(fileName=name, resume=zero, favorite=False)).status_code, 200)
        other = "new.mp3"
        audio.upload_audio(other, BytesIO(b"sample"))
        legacy = dict(favorites=[name, other], progress={name: position, other: position})
        for _ in range(2):
            result = first.post(url + "/import", json=legacy).json()
            self.assertEqual(result["favorites"], [other])
            self.assertEqual(result["progress"], {name: zero, other: position})
        self.assertEqual(second.put(url, json=dict(fileName=name, resume=dict(time=125, duration=120))).status_code, 422)
        self.assertEqual(first.put(url, json=dict(fileName="missing", favorite=True)).status_code, 404)
        self.assertEqual(TestClient(app).get(url).json(), result)

    def test_upload_metadata(self):
        audio.upload_audio("1.mp3", BytesIO(b"sample"), title=" 讲座 ", author="作者",
                           category="课程", tags=[" Vue ", "Vue", "JS"])
        audio.upload_audio("2.mp3", BytesIO(b"sample"), title="  ")
        first, second = audio.scan_and_update()["audios"]
        self.assertEqual(first["title"], "讲座")
        self.assertEqual(first["author"], "作者")
        self.assertEqual(first["category"], "课程")
        self.assertEqual(first["tags"], ["Vue", "JS"])
        self.assertEqual(second["title"], "2.mp3")

    def test_invalid_uploads(self):
        for name in ("../bad.mp3", "bad.exe", "a:b.mp3"):
            with self.assertRaises(ValueError):
                audio.upload_audio(name, BytesIO(b"sample"))
        with patch.object(audio, "UPLOAD_MAX_FILE_SIZE", 2):
            for data in (b"", b"sample"):
                with self.assertRaises(ValueError):
                    audio.upload_audio("bad.mp3", BytesIO(data))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_metadata_survives_rescan(self):
        tmp_path = self.root
        info = tmp_path / "info.json"
        (tmp_path / "old.mp3").touch()
        info.write_text('{"audios":[{"fileName":"old.mp3","playCount":5}]}')
        assert audio.read_audio_info()["audios"][0]["tags"] == []
        audio.update_metadata("old.mp3", " 新标题 ", "作者", "讲座", [" Vue ", "Vue", ""])
        audio.update_play_info("old.mp3", listen_duration=10)
        audio.scan_and_update()
        item = audio.read_audio_info()["audios"][0]
        assert item["title"] == "新标题"
        assert item["category"] == "讲座"
        assert item["author"] == "作者"
        assert item["tags"] == ["Vue"]
        assert item["playCount"] == 5
        assert item["listenDuration"] == 10

    def test_categories(self):
        audio.upload_audio("1.mp3", BytesIO(b"sample"), category="课程")
        audio.update_play_info("1.mp3", play_count=5)
        audio.change_category("create", " 空分类 ")
        with self.assertRaises(ValueError):
            audio.change_category("rename", "课程", "空分类")
        audio.change_category("rename", "课程", "讲座")
        data = audio.scan_and_update()
        self.assertEqual(data["audios"][0]["category"], "讲座")
        self.assertCountEqual(data["categories"], ["空分类", "讲座"])
        audio.change_category("delete", "讲座")
        data = audio.scan_and_update()
        self.assertEqual(data["categories"], ["空分类"])
        self.assertEqual(data["audios"][0]["category"], "")
        self.assertEqual(data["audios"][0]["playCount"], 5)

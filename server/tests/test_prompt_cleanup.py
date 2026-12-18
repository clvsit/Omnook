from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import prompt, prompt_cleanup as cleanup


class PromptCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data_file = self.root / "prompts.json"
        self.write_data([{"id": "live", "categoryId": "missing-category"}])
        self.patchers = [patch.object(prompt, name, value) for name, value in {
            "PROMPTS_FILE": self.data_file,
            "PROMPT_IMAGES_DIR": self.root / "prompts",
            "PROMPT_COMPRESSED_IMAGES_DIR": self.root / "prompts-compressed",
            "PROMPT_THUMBNAILS_DIR": self.root / "prompts-thumbnails",
        }.items()]
        for patcher in self.patchers:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.patchers):
            patcher.stop()
        self.temp.cleanup()

    def write_data(self, items):
        self.data_file.write_text(json.dumps({"categories": [], "prompts": items}), encoding="utf-8")

    def asset(self, relative, content=b"image"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_preview_is_read_only_and_covers_all_asset_locations(self):
        paths = ["prompts/gone/nested/a.png", "prompts/gone.png", "prompts-compressed/gone/a.webp",
                 "prompts-compressed/gone.webp", "prompts-thumbnails/gallery/gone/a.webp", "prompts-thumbnails/covers/gone.webp"]
        for size, path in enumerate(paths, 1):
            self.asset(path, b"x" * size)
        (self.root / "prompts/empty").mkdir()
        live = self.asset("prompts/live/a.png")
        live_cover = self.asset("prompts-thumbnails/covers/live.webp")
        unrelated = self.asset("prompts/notes.txt")
        metadata = self.data_file.read_bytes()
        result = cleanup.scan_orphan_assets()
        self.assertEqual({item["promptId"] for item in result["items"]}, {"gone", "empty"})
        self.assertEqual(result["totalBytes"], 21)
        self.assertEqual(result["fileCount"], 6)
        self.assertEqual(result["entryCount"], 7)
        self.assertEqual(result["warnings"], [])
        self.assertTrue(all((self.root / path).exists() for path in paths))
        self.assertEqual(self.data_file.read_bytes(), metadata)
        deleted = cleanup.delete_orphan_assets(result["scanId"])
        self.assertEqual(len(deleted["deleted"]), 7)
        self.assertEqual(deleted["deletedBytes"], 21)
        self.assertFalse(any((self.root / path).exists() for path in paths))
        self.assertTrue(live.exists() and live_cover.exists() and unrelated.exists())
        self.assertEqual(self.data_file.read_bytes(), metadata)

    def test_restored_prompt_is_protected_even_if_its_category_is_missing(self):
        asset = self.asset("prompts/restored/a.png")
        result = cleanup.scan_orphan_assets()
        self.write_data([{"id": "live"}, {"id": "restored", "categoryId": "missing"}])
        deleted = cleanup.delete_orphan_assets(result["scanId"])
        self.assertEqual(deleted["deleted"], [])
        self.assertEqual(len(deleted["skipped"]), 1)
        self.assertTrue(asset.exists())

    def test_changed_assets_and_new_candidates_are_not_deleted(self):
        changed = self.asset("prompts/changed/a.png")
        removed = self.asset("prompts/removed.png")
        result = cleanup.scan_orphan_assets()
        self.asset("prompts/changed/new.png")
        new_asset = self.asset("prompts/new-orphan/a.png")
        removed.unlink()
        deleted = cleanup.delete_orphan_assets(result["scanId"])
        self.assertEqual(deleted["deleted"], [])
        self.assertEqual(len(deleted["skipped"]), 2)
        self.assertTrue(changed.exists() and new_asset.exists())

    def test_invalid_or_missing_metadata_never_enables_cleanup(self):
        asset = self.asset("prompts/gone/a.png")
        result = cleanup.scan_orphan_assets()
        for content in ('{', '[]', '{"prompts": null}', '{"prompts": [{}]}'):
            self.data_file.write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaises(ValueError):
                cleanup.scan_orphan_assets()
            self.assertTrue(asset.exists())
        with self.assertRaises(ValueError):
            cleanup.delete_orphan_assets(result["scanId"])
        self.data_file.unlink()
        with self.assertRaises(ValueError):
            cleanup.scan_orphan_assets()
        self.assertTrue(asset.exists())

    def test_partial_failure_is_reported_and_does_not_stop_other_entries(self):
        failed = self.asset("prompts/fail/a.png")
        good = self.asset("prompts/good/a.png")
        result = cleanup.scan_orphan_assets()
        original = cleanup.shutil.rmtree
        def remove(path):
            if path.name == "fail":
                raise PermissionError("locked")
            original(path)
        with patch.object(cleanup.shutil, "rmtree", side_effect=remove):
            deleted = cleanup.delete_orphan_assets(result["scanId"])
        self.assertEqual(len(deleted["failed"]), 1)
        self.assertEqual(len(deleted["deleted"]), 1)
        self.assertTrue(failed.exists())
        self.assertFalse(good.exists())
        with self.assertRaises(ValueError):
            cleanup.delete_orphan_assets(result["scanId"])

    def test_links_and_nested_links_are_not_followed(self):
        outside = self.asset("outside/keep.png")
        gallery = self.root / "prompts"
        gallery.mkdir()
        nested = gallery / "nested"
        nested.mkdir()
        try:
            os.symlink(outside.parent, gallery / "linked", target_is_directory=True)
            os.symlink(outside, nested / "link.png")
        except OSError as exc:
            self.skipTest(f"Symlink creation unavailable: {exc}")
        result = cleanup.scan_orphan_assets()
        self.assertEqual(result["items"], [])
        self.assertEqual(len(result["warnings"]), 2)
        cleanup.delete_orphan_assets(result["scanId"])
        self.assertTrue(outside.exists())

    def test_expired_scan_is_rejected(self):
        asset = self.asset("prompts/gone/a.png")
        result = cleanup.scan_orphan_assets()
        with patch.object(cleanup.time, "monotonic", return_value=cleanup.time.monotonic() + cleanup._SCAN_TTL + 1):
            with self.assertRaises(ValueError):
                cleanup.delete_orphan_assets(result["scanId"])
        self.assertTrue(asset.exists())

    def test_reparse_point_attribute_blocks_nested_directory_traversal(self):
        asset = self.asset("prompts/gone/linked/a.png")
        linked = asset.parent
        original = Path.lstat
        def lstat(path):
            info = original(path)
            if path == linked:
                return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
            return info
        with patch.object(Path, "lstat", lstat):
            result = cleanup.scan_orphan_assets()
        self.assertEqual(result["items"], [])
        self.assertEqual(len(result["warnings"]), 1)
        self.assertTrue(asset.exists())

    @unittest.skipUnless(os.name == "nt", "Windows paths are case-insensitive")
    def test_windows_case_difference_does_not_turn_live_assets_into_orphans(self):
        asset = self.asset("prompts/LIVE/a.png")
        self.assertEqual(cleanup.scan_orphan_assets()["items"], [])
        self.assertTrue(asset.exists())

    def test_http_scan_and_explicit_confirmation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.prompt import router

        app = FastAPI()
        app.include_router(router)
        asset = self.asset("prompts/gone/a.png")
        with TestClient(app) as client:
            response = client.post("/api/prompts/orphan-assets/scan")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(asset.exists())
            url = "/api/prompts/orphan-assets/cleanup"
            self.assertEqual(client.post(url, json={}).status_code, 422)
            self.assertEqual(client.post(url, json={"scanId": "../../anything"}).status_code, 409)
            confirmed = client.post(url, json={"scanId": response.json()["scanId"]})
            self.assertEqual(confirmed.status_code, 200)
            self.assertEqual(len(confirmed.json()["deleted"]), 1)
            self.assertFalse(asset.exists())
            self.assertEqual(client.post(url, json={"scanId": response.json()["scanId"]}).status_code, 409)

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import bookmark
from models.bookmark import BookmarkStateUpdate


class LinkIntegrationTests(unittest.TestCase):
    def test_activity_survives_edits_and_stale_writes(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.bookmark import router
        endpoint = "/api/bookmarks"
        activity = endpoint + "/activity"
        app = FastAPI()
        app.include_router(router)
        with tempfile.TemporaryDirectory() as folder, patch.object(
            bookmark, "BOOKMARKS_FILE", Path(folder) / "bookmarks.json"
        ), patch.object(bookmark, "BOOKMARK_IMAGES_DIR", Path(folder) / "images"):
            a, b = TestClient(app), TestClient(app)
            row = {"id": "a", "title": "A", "url": "https://example.org", "favorite": True}
            original = {"bookmarks": [row], "baseVersion": ""}
            version = a.put(endpoint, json=original).json()["updatedAt"]
            old = b.get(endpoint).json()
            self.assertEqual(a.get(endpoint, params={"revision": old["revision"]}).json(), {"revision": old["revision"]})
            for _ in range(2):
                b.patch(activity, json={"action": "visit", "id": "a"}).raise_for_status()
            b.patch(activity, json={"action": "view", "id": "__history__"}).raise_for_status()
            seen = a.get(endpoint, params={"revision": old["revision"]}).json()
            self.assertEqual(list(seen["visits"]), ["a"])
            self.assertEqual(seen["updatedAt"], version)
            row["favorite"] = False
            a.put(endpoint, json={**original, "baseVersion": version}).raise_for_status()
            self.assertEqual(b.put(endpoint, json={**original, "baseVersion": version}).status_code, 409)
            saved = TestClient(app).get(endpoint).json()
            self.assertEqual(saved["lastView"], "__history__")
            self.assertEqual(saved["visits"], seen["visits"])
            self.assertFalse(saved["bookmarks"][0]["favorite"])
            a.patch(activity, json={"action": "clear"}).raise_for_status()
            cleared = b.get(endpoint).json()
            self.assertEqual(cleared["visits"], {})
            self.assertEqual(cleared["bookmarks"], saved["bookmarks"])
            a.patch(activity, json={"action": "visit", "id": "a"}).raise_for_status()
            b.put(endpoint, json={"bookmarks": [], "baseVersion": saved["updatedAt"]}).raise_for_status()
            self.assertEqual(a.get(endpoint).json()["visits"], {})
            self.assertEqual(a.patch(activity, json={"action": "visit", "id": "a"}).status_code, 404)

    def test_migration_marker_and_metadata_survive_updates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(bookmark, 'BOOKMARKS_FILE', root / 'links.json'), patch.object(bookmark, 'BOOKMARK_IMAGES_DIR', root / 'images'):
                payload = BookmarkStateUpdate(bookmarks=[{'id': 'link', 'favorite': True, 'tag': '资料', 'folderId': 'folder'}], folders=[{'id': 'folder', 'name': '目录'}], tags=[{'id': 'tag', 'name': '资料'}], quickLinksMigrated=True)
                state = payload.model_dump() if hasattr(payload, 'model_dump') else payload.dict()
                bookmark.write_bookmark_state(state)
                loaded = bookmark.read_bookmark_state()
                self.assertTrue(loaded['quickLinksMigrated'])
                self.assertEqual(loaded['bookmarks'][0]['tag'], '资料')
                self.assertEqual(loaded['folders'], state['folders'])
                # Older clients omitting the marker cannot trigger re-imports.
                bookmark.write_bookmark_state({'bookmarks': [], 'folders': state['folders'], 'tags': state['tags']})
                loaded = bookmark.read_bookmark_state()
                self.assertTrue(loaded['quickLinksMigrated'])
                self.assertEqual(loaded['bookmarks'], [])


if __name__ == '__main__':
    unittest.main()

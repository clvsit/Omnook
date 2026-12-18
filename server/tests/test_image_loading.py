import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services import image
from routers import image as image_router


class ImageLoadingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patchers = [patch.object(image, 'IMAGE_DIR', self.root / 'images'),
                         patch.object(image, 'IMAGE_INFO_FILE', self.root / 'info.json')]
        for patcher in self.patchers: patcher.start()
        self.folder = image.create_folder('风景')
        data = BytesIO()
        Image.new('RGB', (2400, 1200), 'green').save(data, 'PNG')
        self.content = data.getvalue()
        self.uploaded = image.upload_images(self.folder['id'], [('A.png', '.png', self.content), ('B.png', '.png', self.content), ('C.png', '.png', self.content)])
        app = FastAPI()
        app.include_router(image_router.router)
        self.client = TestClient(app)
        self.app = app

    def test_activity_sync_filters_and_cleanup(self):
        url = '/api/image/activity'
        a, b, c = [item['id'] for item in self.uploaded]
        folder = self.folder['id']
        with TestClient(self.app) as other:
            self.client.put(url, json={'action': 'folder', 'id': folder}).raise_for_status()
            other.put(url, json={'action': 'importFolder', 'id': '__all__'}).raise_for_status()
            self.client.put(url, json={'action': 'favorite', 'id': a}).raise_for_status()
            for key in (a, b, c, a):
                other.put(url, json={'action': 'view', 'id': key}).raise_for_status()
            state = self.client.get(url).json()
            self.assertEqual(state['history'], [a, c, b])
            self.assertEqual(state['folder'], folder)
            self.assertEqual(state['favorites'], [a])
            self.assertEqual(other.get(url, params={'revision': state['revision']}).json(), {'revision': state['revision']})
            page = other.get('/api/image?collection=history&offset=1&limit=1').json()
            self.assertEqual(page['total'], 3)
            self.assertEqual(page['images'][0]['id'], c)
            self.assertTrue(page['hasMore'])
            self.assertEqual(other.get('/api/image?collection=favorites&keyword=B.png').json()['total'], 0)
            dest = image.create_folder('移动后')
            image.move_images([a], dest['id'])
            self.assertEqual(other.get('/api/image?collection=favorites').json()['images'][0]['folderId'], dest['id'])
            other.put(url, json={'action': 'clear'}).raise_for_status()
            self.assertEqual(self.client.get(url).json()['history'], [])
            self.assertEqual(self.client.get(url).json()['favorites'], [a])
            other.put(url, json={'action': 'unfavorite', 'id': a}).raise_for_status()
            self.assertEqual(self.client.get(url).json()['favorites'], [])
            other.put(url, json={'action': 'favorite', 'id': b}).raise_for_status()
            image.delete_folder(folder)
            self.assertEqual(self.client.get(url).json()['favorites'], [])
            self.assertIsNone(self.client.get(url).json()['folder'])
            self.assertEqual(other.put(url, json={'action': 'view', 'id': b}).status_code, 404)
            self.assertEqual(other.get('/api/image?collection=invalid').status_code, 422)

    def tearDown(self):
        self.client.close()
        for patcher in reversed(self.patchers): patcher.stop()
        self.temp.cleanup()

    def test_pagination_filtering_order_and_validation(self):
        first = self.client.get('/api/image', params={'offset': 0, 'limit': 2, 'sort': 'name'}).json()
        self.assertEqual(first['total'], 3)
        self.assertTrue(first['hasMore'])
        self.assertEqual([x['title'] for x in first['images']], ['A', 'B'])
        last = self.client.get('/api/image', params={'offset': 2, 'limit': 2, 'sort': 'name'}).json()
        self.assertEqual([x['title'] for x in last['images']], ['C'])
        self.assertFalse(last['hasMore'])
        filtered = self.client.get('/api/image', params={'offset': 0, 'keyword': '风景'}).json()
        self.assertEqual(filtered['total'], 3)
        self.assertEqual(self.client.get('/api/image', params={'offset': -1}).status_code, 422)
        self.assertEqual(len(self.client.get('/api/image').json()['images']), 3)

    def test_derivatives_are_bounded_cached_and_original_is_preserved(self):
        item = self.uploaded[0]
        original = image.image_file_path(item['id'])
        version = item['imageVersion']
        for kind, maximum in [('thumbnail', 480), ('preview', 1920)]:
            response = self.client.get(f"/api/image/{item['id']}/{kind}", params={'v': version})
            self.assertEqual(response.status_code, 200)
            self.assertIn('immutable', response.headers['cache-control'])
            with Image.open(BytesIO(response.content)) as decoded:
                self.assertEqual(decoded.format, 'WEBP')
                self.assertLessEqual(max(decoded.size), maximum)
            path, _ = image.image_derivative_path(item['id'], kind)
            stamp = path.stat().st_mtime_ns
            image.image_derivative_path(item['id'], kind)
            self.assertEqual(path.stat().st_mtime_ns, stamp)
        self.assertEqual(original.read_bytes(), self.content)
        stale = self.client.get(f"/api/image/{item['id']}/thumbnail?v=old")
        self.assertEqual(stale.headers['cache-control'], 'private, no-cache')
        image.delete_image(item['id'])
        self.assertFalse((self.root / 'image-derivatives' / item['id']).exists())
        self.assertEqual(self.client.get(f"/api/image/{item['id']}/file").status_code, 404)

    def test_metadata_cache_and_versions_survive_metadata_edits_and_moves(self):
        item = self.uploaded[0]
        with patch.object(image, '_load_unlocked', wraps=image._load_unlocked) as loader:
            image.read_library()
            for _ in range(5): image.image_file_path(item['id'])
            self.assertLessEqual(loader.call_count, 1)
        folder = image.create_folder('新目录')
        updated = image.update_image(item['id'], title='renamed', folder_id=folder['id'])
        self.assertEqual(updated['imageVersion'], item['imageVersion'])
        self.assertEqual(image.get_image(item['id'])['folderId'], folder['id'])
        self.assertEqual(image.list_image_page(folder_id=folder['id'])['total'], 1)

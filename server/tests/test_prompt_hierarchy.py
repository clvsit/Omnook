from __future__ import annotations

import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import prompt
from services import prompt_thumbnails
from PIL import Image


class PromptHierarchyTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.prompts_file = root / "prompts.json"
        self.images_dir = root / "images"
        self.compressed_dir = root / "compressed"
        self.thumbnails_dir = root / "thumbnails"
        self.patchers = [
            patch.object(prompt, "PROMPTS_FILE", self.prompts_file),
            patch.object(prompt, "PROMPT_IMAGES_DIR", self.images_dir),
            patch.object(prompt, "PROMPT_COMPRESSED_IMAGES_DIR", self.compressed_dir),
            patch.object(prompt, "PROMPT_THUMBNAILS_DIR", self.thumbnails_dir),
            patch.object(prompt_thumbnails, "PROMPT_COMPRESSED_IMAGES_DIR", self.compressed_dir),
            patch.object(prompt_thumbnails, "PROMPT_THUMBNAILS_DIR", self.thumbnails_dir),
        ]
        for patcher in self.patchers:
            patcher.start()

    def tearDown(self):
        for patcher in reversed(self.patchers):
            patcher.stop()
        self.temp_dir.cleanup()

    def test_standard_prompt_belongs_to_storyline_and_cascades_on_delete(self):
        category = prompt.create_category("写作")
        storyline = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        child = prompt.create_prompt(category["id"], storyline["id"], "第一幕")

        self.assertEqual(child["storylineId"], storyline["id"])
        with self.assertRaises(KeyError):
            prompt.create_prompt(category["id"], "missing", "无效")

        prompt.delete_prompt(storyline["id"])
        self.assertEqual(prompt.list_prompts(), [])

    def test_prompt_usage_and_favorites_across_clients(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.prompt import router
        app = FastAPI()
        app.include_router(router)
        url = "/api/prompts/activity"
        category = prompt.create_category("写作")
        parent = prompt.create_prompt(category["id"], None, "故事线", prompt_type="storyline")
        child = prompt.create_prompt(category["id"], parent["id"], "第一幕", content="不应出现在使用记录中")
        key = child["id"]
        variant = child["variants"][0]["id"]
        with TestClient(app) as a, TestClient(app) as b:
            a.post(url, json=dict(action="favorite", promptId=key)).raise_for_status()
            change = dict(action="use", promptId=key, variantId=variant, eventId="event-1")
            b.post(url, json=change).raise_for_status()
            a.post(url, json=change).raise_for_status()
            state = b.get(url).json()
            row = state["activities"][key]
            self.assertTrue(row["favorite"])
            self.assertEqual(row["count"], 1)
            self.assertEqual(row["variantId"], variant)
            self.assertNotIn("content", row)
            self.assertEqual(a.get(url, params=dict(revision=state["revision"])).json(), {"revision": state["revision"]})
            a.post(url, json=dict(change, eventId="event-2")).raise_for_status()
            self.assertEqual(b.get(url).json()["activities"][key]["count"], 2)
            self.assertEqual(a.post(url, json=dict(change, variantId="missing")).status_code, 400)
            b.post(url, json=dict(action="use", promptId=parent["id"], eventId="story")).raise_for_status()
            self.assertEqual(a.get(url).json()["activities"][key]["count"], 2)
            stored = next(p for p in prompt.list_prompts() if p["id"] == key)
            self.assertEqual(stored["updatedAt"], child["updatedAt"])
            a.post(url, json=dict(action="clear")).raise_for_status()
            self.assertEqual(b.get(url).json()["activities"][key]["count"], 0)
            self.assertTrue(b.get(url).json()["activities"][key]["favorite"])
            b.post(url, json=dict(action="unfavorite", promptId=key)).raise_for_status()
            self.assertEqual(a.get(url).json()["activities"], {})
            prompt.delete_prompt(parent["id"])
            self.assertEqual(a.post(url, json=change).status_code, 404)

    def test_prompt_without_storyline_can_move_categories_only_after_detaching(self):
        first_category = prompt.create_category("写作")
        second_category = prompt.create_category("绘画")
        storyline = prompt.create_prompt(first_category["id"], None, "主线", prompt_type="storyline")
        child = prompt.create_prompt(first_category["id"], storyline["id"], "场景", content="文字")
        prompt.update_prompt(storyline["id"], graph={
            "nodes": [{"id": "node", "promptId": child["id"]}], "edges": [],
        })
        from models.prompt import PromptUpdate
        from routers.prompt import update_prompt as route_update_prompt
        self.assertEqual(
            route_update_prompt(child["id"], PromptUpdate(title="场景新版"))["prompt"]["storylineId"],
            storyline["id"],
        )

        with self.assertRaisesRegex(ValueError, "先从故事线中移出"):
            prompt.update_prompt(child["id"], categoryId=second_category["id"])
        with self.assertRaisesRegex(ValueError, "先从故事线中移出"):
            prompt.update_prompt(child["id"], categoryId=second_category["id"], storylineId=None)
        with self.assertRaisesRegex(ValueError, "手动移除"):
            prompt.update_prompt(child["id"], storylineId=None)
        self.assertEqual(next(item for item in prompt.list_prompts() if item["id"] == child["id"])["storylineId"], storyline["id"])

        prompt.update_prompt(storyline["id"], graph={"nodes": [], "edges": []})
        detached = route_update_prompt(child["id"], PromptUpdate(storylineId=None))["prompt"]
        self.assertIsNone(detached["storylineId"])
        with self.assertRaisesRegex(ValueError, "先将无故事线 Prompt 移至目标类目"):
            prompt.update_prompt(child["id"], categoryId=second_category["id"], storylineId=storyline["id"])
        migrated = prompt.update_prompt(child["id"], categoryId=second_category["id"])
        self.assertEqual(migrated["categoryId"], second_category["id"])
        self.assertIsNone(migrated["storylineId"])
        self.assertEqual(migrated["variants"][0]["content"], "文字")
        with self.assertRaisesRegex(ValueError, "同一类目"):
            prompt.update_prompt(child["id"], storylineId=storyline["id"])

    def test_create_and_reorder_prompts_without_storyline(self):
        category = prompt.create_category("写作")
        first = prompt.create_prompt(category["id"], None, "独立一")
        second = prompt.create_prompt(category["id"], None, "独立二")
        self.assertIsNone(first["storylineId"])
        self.assertIsNone(second["storylineId"])
        prompt.reorder_prompts(category["id"], [second["id"], first["id"]])
        items = {item["id"]: item for item in prompt.list_prompts()}
        self.assertEqual(items[second["id"]]["order"], 0)
        self.assertEqual(items[first["id"]]["order"], 1)
        with self.assertRaises(KeyError):
            prompt.create_prompt(category["id"], "missing", "无效")

    def test_move_whole_storyline_to_another_category(self):
        first_category = prompt.create_category("写作")
        second_category = prompt.create_category("绘画")
        target_story = prompt.create_prompt(second_category["id"], None, "已有故事线", prompt_type="storyline")
        storyline = prompt.create_prompt(first_category["id"], None, "主线", prompt_type="storyline")
        first = prompt.create_prompt(first_category["id"], storyline["id"], "第一幕", content="原始文字")
        second = prompt.create_prompt(first_category["id"], storyline["id"], "第二幕")
        orphan = prompt.create_prompt(first_category["id"], None, "独立 Prompt")
        _, variant = prompt.create_variant(first["id"], name="改写版")
        graph = {
            "nodes": [{"id": "n1", "promptId": first["id"]}, {"id": "n2", "promptId": second["id"]}],
            "edges": [{"id": "e1", "source": "n1", "target": "n2", "label": "继续"}],
        }
        prompt.update_prompt(storyline["id"], graph=graph)
        buffer = BytesIO()
        Image.new("RGB", (120, 80), "#6547d8").save(buffer, "PNG")
        filename = prompt.upload_gallery_images(first["id"], [("result", ".png", buffer.getvalue())], variant["id"])[0]["name"]
        cover = prompt.upload_prompt_image(first["id"], ".png", buffer.getvalue())

        with self.assertRaises(KeyError):
            prompt.update_prompt(storyline["id"], categoryId="missing")
        self.assertEqual(next(item for item in prompt.list_prompts() if item["id"] == first["id"])["categoryId"], first_category["id"])

        from models.prompt import PromptUpdate
        from routers.prompt import update_prompt as route_update_prompt
        moved = route_update_prompt(storyline["id"], PromptUpdate(categoryId=second_category["id"]))["prompt"]
        items = {item["id"]: item for item in prompt.list_prompts()}
        self.assertEqual(moved["categoryId"], second_category["id"])
        self.assertEqual(items[storyline["id"]]["categoryId"], second_category["id"])
        self.assertEqual(items[storyline["id"]]["graph"], graph)
        self.assertGreater(items[storyline["id"]]["order"], items[target_story["id"]].get("order", 999999))
        for child in (first, second):
            self.assertEqual(items[child["id"]]["categoryId"], second_category["id"])
            self.assertEqual(items[child["id"]]["storylineId"], storyline["id"])
        self.assertEqual(items[orphan["id"]]["categoryId"], first_category["id"])
        self.assertEqual(items[first["id"]]["galleryVariants"][filename], variant["id"])
        self.assertEqual(items[first["id"]]["variants"][1]["id"], variant["id"])
        self.assertTrue(prompt.get_gallery_image_path(first["id"], filename).is_file())
        self.assertEqual(prompt.prompt_image_path(first["id"]).name, cover["imageName"])
        self.assertEqual({item["id"] for item in prompt.list_prompts(first_category["id"])}, {orphan["id"]})
        prompt.delete_category(first_category["id"])
        self.assertEqual({item["id"] for item in prompt.list_prompts()}, {target_story["id"], storyline["id"], first["id"], second["id"]})
        self.assertTrue(prompt.get_gallery_image_path(first["id"], filename).is_file())
        self.assertTrue(prompt.prompt_image_path(first["id"]).is_file())

    def test_batch_move_preserves_storylines_variants_and_images(self):
        first_category = prompt.create_category("来源一")
        second_category = prompt.create_category("来源二")
        target_category = prompt.create_category("目标")
        existing = prompt.create_prompt(target_category["id"], None, "已有 Prompt")
        existing_story = prompt.create_prompt(target_category["id"], None, "已有故事线", prompt_type="storyline")
        story = prompt.create_prompt(first_category["id"], None, "故事线", prompt_type="storyline")
        child = prompt.create_prompt(first_category["id"], story["id"], "子项", content="原文")
        hidden_child = prompt.create_prompt(first_category["id"], story["id"], "未勾选子项")
        orphan = prompt.create_prompt(second_category["id"], None, "独立 Prompt")
        untouched = prompt.create_prompt(first_category["id"], None, "保留")
        graph = {"nodes": [{"id": "n1", "promptId": child["id"]}, {"id": "n2", "promptId": hidden_child["id"]}],
                 "edges": [{"id": "e1", "source": "n1", "target": "n2", "label": "继续"}]}
        prompt.update_prompt(story["id"], graph=graph)
        _, variant = prompt.create_variant(child["id"], name="另一版本")
        buffer = BytesIO()
        Image.new("RGB", (32, 32), "green").save(buffer, "PNG")
        filename = prompt.upload_gallery_images(child["id"], [("result", ".png", buffer.getvalue())], variant["id"])[0]["name"]
        prompt.upload_prompt_image(child["id"], ".png", buffer.getvalue())
        before = {item["id"]: item for item in prompt.list_prompts()}

        result = prompt.move_prompts([story["id"], orphan["id"], child["id"], story["id"], existing["id"]], target_category["id"])
        self.assertEqual({item["id"] for item in result["prompts"]}, {story["id"], child["id"], hidden_child["id"], orphan["id"]})
        self.assertEqual(result["skippedIds"], [existing["id"]])
        after = {item["id"]: item for item in prompt.list_prompts()}
        for item in result["prompts"]:
            self.assertEqual(after[item["id"]]["categoryId"], target_category["id"])
        self.assertEqual(after[child["id"]]["storylineId"], story["id"])
        self.assertEqual(after[hidden_child["id"]].get("order"), before[hidden_child["id"]].get("order"))
        self.assertEqual(after[story["id"]]["graph"], graph)
        self.assertEqual(after[child["id"]]["variants"], before[child["id"]]["variants"])
        self.assertEqual(after[child["id"]]["galleryVariants"][filename], variant["id"])
        self.assertGreater(after[orphan["id"]]["order"], before[existing["id"]].get("order", 999999))
        self.assertGreater(after[story["id"]]["order"], before[existing_story["id"]].get("order", 999999))
        self.assertEqual(after[untouched["id"]], before[untouched["id"]])
        self.assertEqual(after[existing["id"]], before[existing["id"]])
        self.assertTrue(prompt.get_gallery_image_path(child["id"], filename).is_file())
        self.assertTrue(prompt.prompt_image_path(child["id"]).is_file())

    def test_batch_move_rejects_invalid_batches_without_partial_changes(self):
        source = prompt.create_category("来源")
        target = prompt.create_category("目标")
        orphan = prompt.create_prompt(source["id"], None, "独立项")
        story = prompt.create_prompt(source["id"], None, "故事线", prompt_type="storyline")
        child = prompt.create_prompt(source["id"], story["id"], "子项")
        original = self.prompts_file.read_bytes()
        cases = [
            ([orphan["id"], "missing"], target["id"], KeyError),
            ([orphan["id"], story["id"]], "missing", KeyError),
            ([orphan["id"], child["id"]], target["id"], ValueError),
            ([], target["id"], ValueError),
        ]
        for ids, category_id, error in cases:
            with self.subTest(ids=ids, category_id=category_id):
                with self.assertRaises(error):
                    prompt.move_prompts(ids, category_id)
                self.assertEqual(self.prompts_file.read_bytes(), original)

    def test_batch_move_is_idempotent_and_preserves_root_order(self):
        source = prompt.create_category("来源")
        target = prompt.create_category("目标")
        first = prompt.create_prompt(source["id"], None, "第一项")
        second = prompt.create_prompt(source["id"], None, "第二项")
        prompt.reorder_prompts(source["id"], [second["id"], first["id"]])
        result = prompt.move_prompts([first["id"], second["id"], first["id"]], target["id"])
        self.assertEqual(len(result["prompts"]), 2)
        after = {item["id"]: item for item in prompt.list_prompts()}
        self.assertLess(after[second["id"]]["order"], after[first["id"]]["order"])
        retry = prompt.move_prompts([first["id"], second["id"]], target["id"])
        self.assertEqual(retry["prompts"], [])
        self.assertEqual(set(retry["skippedIds"]), {first["id"], second["id"]})
        self.assertEqual({item["id"]: item for item in prompt.list_prompts()}, after)

    def test_batch_move_http_endpoint_and_validation(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.prompt import router

        app = FastAPI()
        app.include_router(router)
        source = prompt.create_category("来源")
        target = prompt.create_category("目标")
        orphan = prompt.create_prompt(source["id"], None, "独立项")
        story = prompt.create_prompt(source["id"], None, "故事线", prompt_type="storyline")
        child = prompt.create_prompt(source["id"], story["id"], "子项")
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/prompts/move-batch", json={"promptIds": [], "categoryId": target["id"]}).status_code, 422)
            self.assertEqual(client.post("/api/prompts/move-batch", json={"promptIds": ["missing"], "categoryId": target["id"]}).status_code, 404)
            self.assertEqual(client.post("/api/prompts/move-batch", json={"promptIds": [child["id"]], "categoryId": target["id"]}).status_code, 400)
            response = client.post("/api/prompts/move-batch", json={"promptIds": [orphan["id"]], "categoryId": target["id"]})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["success"])
            self.assertEqual(response.json()["prompts"][0]["categoryId"], target["id"])

    def test_legacy_graph_references_are_inferred_as_parent_relationships(self):
        legacy = {
            "categories": [{"id": "cat", "name": "写作"}, {"id": "other", "name": "绘画"}],
            "prompts": [
                {
                    "id": "story", "categoryId": "cat", "title": "主线", "type": "storyline",
                    "graph": {"nodes": [{"id": "node", "promptId": "scene"}], "edges": []},
                },
                {"id": "scene", "categoryId": "cat", "title": "场景", "type": "standard"},
            ],
        }
        self.prompts_file.write_text(json.dumps(legacy), encoding="utf-8")

        items = {item["id"]: item for item in prompt.list_prompts()}
        self.assertEqual(items["scene"]["storylineId"], "story")
        self.assertIsNone(items["story"]["storylineId"])
        prompt.update_prompt("story", categoryId="other")
        moved = {item["id"]: item for item in prompt.list_prompts()}
        self.assertEqual(moved["scene"]["categoryId"], "other")
        self.assertEqual(moved["scene"]["storylineId"], "story")

    def test_legacy_prompt_becomes_initial_variant_without_rewriting_images(self):
        legacy = {
            "categories": [{"id": "cat", "name": "写作"}],
            "prompts": [{
                "id": "story", "categoryId": "cat", "title": "主线", "type": "storyline",
            }, {
                "id": "scene", "categoryId": "cat", "storylineId": "story",
                "title": "场景", "type": "standard", "content": "旧文字",
            }],
        }
        self.prompts_file.write_text(json.dumps(legacy), encoding="utf-8")
        scene = next(item for item in prompt.list_prompts() if item["id"] == "scene")
        self.assertEqual(scene["variants"][0]["content"], "旧文字")
        self.assertEqual(scene["activeVariantId"], "scene-v1")
        self.assertEqual(scene["galleryVariants"], {})
        self.assertNotIn("variants", json.loads(self.prompts_file.read_text(encoding="utf-8"))["prompts"][1])

    def test_variants_keep_independent_text_and_gallery_links(self):
        category = prompt.create_category("写作")
        story = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        scene = prompt.create_prompt(category["id"], story["id"], "场景", content="原版文字")
        first_id = scene["activeVariantId"]
        scene, variant = prompt.create_variant(scene["id"], first_id, "暖色版")
        scene = prompt.update_prompt(scene["id"], variantId=variant["id"], variantName="暖光版", content="调整后的文字")
        self.assertEqual(scene["content"], "原版文字")
        self.assertEqual(scene["variants"][1]["content"], "调整后的文字")
        buffer = BytesIO()
        Image.new("RGB", (120, 80), "#6547d8").save(buffer, "PNG")
        filename = prompt.upload_gallery_images(scene["id"], [("result", ".png", buffer.getvalue())], variant["id"])[0]["name"]
        self.assertEqual(prompt.list_prompt_gallery(scene["id"], variant_id=variant["id"])["total"], 1)
        self.assertEqual(prompt.list_prompt_gallery(scene["id"], variant_id=first_id)["total"], 0)
        self.assertEqual(prompt.list_prompt_gallery(scene["id"], variant_id="__unassigned__")["total"], 0)
        prompt.set_gallery_image_variant(scene["id"], filename, None)
        self.assertEqual(prompt.list_prompt_gallery(scene["id"], variant_id="__unassigned__")["total"], 1)
        prompt.set_gallery_image_variant(scene["id"], filename, variant["id"])
        scene = prompt.activate_variant(scene["id"], variant["id"])
        self.assertEqual(scene["content"], "调整后的文字")
        scene = prompt.delete_variant(scene["id"], variant["id"])
        self.assertEqual(scene["activeVariantId"], first_id)
        self.assertEqual(scene["content"], "原版文字")
        self.assertEqual(prompt.list_prompt_gallery(scene["id"], variant_id="__unassigned__")["total"], 1)
        self.assertTrue(prompt.get_gallery_image_path(scene["id"], filename).is_file())
        with self.assertRaises(ValueError):
            prompt.delete_variant(scene["id"], first_id)

    def test_reorder_variants_preserves_default_text_and_gallery_links(self):
        category = prompt.create_category("写作")
        story = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        scene = prompt.create_prompt(category["id"], story["id"], "场景", content="原版文字")
        first_id = scene["activeVariantId"]
        _, second = prompt.create_variant(scene["id"], first_id, "第二版")
        _, third = prompt.create_variant(scene["id"], first_id, "第三版")
        prompt.update_prompt(scene["id"], variantId=second["id"], content="第二版文字")
        prompt.activate_variant(scene["id"], second["id"])
        buffer = BytesIO()
        Image.new("RGB", (120, 80), "#6547d8").save(buffer, "PNG")
        filename = prompt.upload_gallery_images(scene["id"], [("result", ".png", buffer.getvalue())], third["id"])[0]["name"]

        reordered = prompt.reorder_variants(scene["id"], [third["id"], first_id, second["id"]])
        self.assertEqual([variant["id"] for variant in reordered["variants"]], [third["id"], first_id, second["id"]])
        self.assertEqual(reordered["activeVariantId"], second["id"])
        self.assertEqual(reordered["content"], "第二版文字")
        self.assertEqual(reordered["galleryVariants"][filename], third["id"])
        persisted = next(item for item in prompt.list_prompts() if item["id"] == scene["id"])
        self.assertEqual([variant["id"] for variant in persisted["variants"]], [third["id"], first_id, second["id"]])

        for invalid in ([first_id, second["id"]], [first_id, first_id, third["id"]], [first_id, second["id"], "unknown"]):
            with self.assertRaises(ValueError):
                prompt.reorder_variants(scene["id"], invalid)
        with self.assertRaises(KeyError):
            prompt.reorder_variants(story["id"], [first_id])

    def test_upload_generates_cached_webp_thumbnail(self):
        category = prompt.create_category("写作")
        storyline = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        child = prompt.create_prompt(category["id"], storyline["id"], "第一幕")
        buffer = BytesIO()
        Image.new("RGB", (1200, 800), "#6547d8").save(buffer, "PNG")

        result = prompt.upload_prompt_image(child["id"], ".png", buffer.getvalue())
        thumbnail = prompt.prompt_thumbnail_path(child["id"])
        compressed = prompt_thumbnails.compressed_cover_path(child["id"])
        uploaded_gallery = prompt.upload_gallery_images(
            child["id"], [("gallery image", ".png", buffer.getvalue())]
        )
        gallery_original = prompt.get_gallery_image_path(child["id"], uploaded_gallery[0]["name"])
        gallery_compressed = prompt_thumbnails.compressed_gallery_path(child["id"], uploaded_gallery[0]["name"])
        gallery_thumbnail = prompt.get_gallery_thumbnail_path(child["id"], uploaded_gallery[0]["name"])

        self.assertEqual(result["imageName"], f"{child['id']}.png")
        self.assertTrue(result["imageVersion"])
        self.assertTrue(compressed.is_file())
        self.assertTrue(thumbnail.is_file())
        self.assertTrue(gallery_original.is_file())
        self.assertTrue(gallery_compressed.is_file())
        self.assertTrue(gallery_thumbnail.is_file())
        with thumbnail.open("rb") as thumbnail_file:
            with Image.open(thumbnail_file) as image:
                image.load()
                self.assertEqual(image.size, prompt_thumbnails.COVER_SIZE)
                self.assertEqual(image.format, "WEBP")

        prompt.delete_prompt(child["id"])
        self.assertFalse((self.images_dir / result["imageName"]).exists())
        self.assertFalse(compressed.exists())
        self.assertFalse(thumbnail.exists())
        self.assertFalse(gallery_original.exists())
        self.assertFalse(gallery_compressed.exists())
        self.assertFalse(gallery_thumbnail.exists())

    def test_gallery_image_replaces_cover_and_deletes_previous_cover(self):
        category = prompt.create_category("写作")
        storyline = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        child = prompt.create_prompt(category["id"], storyline["id"], "第一幕")
        old_cover = BytesIO()
        Image.new("RGB", (40, 30), "#111111").save(old_cover, "JPEG")
        previous = prompt.upload_prompt_image(child["id"], ".jpg", old_cover.getvalue())
        gallery = BytesIO()
        Image.new("RGB", (80, 60), "#22aa66").save(gallery, "PNG")
        uploaded = prompt.upload_gallery_images(child["id"], [("effect", ".png", gallery.getvalue())])
        filename = uploaded[0]["name"]

        result = prompt.set_cover_from_gallery(child["id"], filename)

        self.assertEqual(result["imageName"], f"{child['id']}.png")
        self.assertNotEqual(result["imageVersion"], previous["imageVersion"])
        self.assertFalse((self.images_dir / previous["imageName"]).exists())
        self.assertEqual(prompt.prompt_image_path(child["id"]).read_bytes(), gallery.getvalue())
        self.assertTrue(prompt.get_gallery_image_path(child["id"], filename).is_file())
        self.assertTrue(prompt.prompt_thumbnail_path(child["id"]).is_file())
        saved = next(item for item in prompt.list_prompts() if item["id"] == child["id"])
        self.assertTrue(saved["hasImage"])
        self.assertEqual(saved["imageName"], result["imageName"])
        with self.assertRaises(FileNotFoundError):
            prompt.set_cover_from_gallery(child["id"], "missing.png")

    def test_move_gallery_image_preserves_derivatives_and_avoids_name_collision(self):
        first_category = prompt.create_category("写作")
        second_category = prompt.create_category("绘画")
        first_story = prompt.create_prompt(first_category["id"], None, "主线", prompt_type="storyline")
        second_story = prompt.create_prompt(second_category["id"], None, "画集", prompt_type="storyline")
        source = prompt.create_prompt(first_category["id"], first_story["id"], "来源")
        target = prompt.create_prompt(second_category["id"], second_story["id"], "目标")
        buffer = BytesIO()
        Image.new("RGB", (160, 100), "#6547d8").save(buffer, "PNG")
        content = buffer.getvalue()
        name = prompt.upload_gallery_images(source["id"], [("scene", ".png", content)], source["activeVariantId"])[0]["name"]
        prompt.upload_gallery_images(target["id"], [("scene", ".png", content)])
        source_original = prompt.get_gallery_image_path(source["id"], name)
        source_compressed = prompt_thumbnails.compressed_gallery_path(source["id"], name)
        source_thumbnail = prompt_thumbnails.gallery_thumbnail_path(source["id"], name)
        compressed_bytes = source_compressed.read_bytes()
        thumbnail_bytes = source_thumbnail.read_bytes()

        moved = prompt.move_gallery_image(source["id"], name, target["id"])

        self.assertEqual(moved["name"], "scene_1.png")
        self.assertFalse(source_original.exists())
        self.assertFalse(source_compressed.exists())
        self.assertFalse(source_thumbnail.exists())
        self.assertEqual(prompt.get_gallery_image_path(target["id"], moved["name"]).read_bytes(), content)
        self.assertEqual(prompt_thumbnails.compressed_gallery_path(target["id"], moved["name"]).read_bytes(), compressed_bytes)
        self.assertEqual(prompt_thumbnails.gallery_thumbnail_path(target["id"], moved["name"]).read_bytes(), thumbnail_bytes)
        self.assertEqual(prompt.list_prompt_gallery(source["id"])["total"], 0)
        self.assertEqual(prompt.list_prompt_gallery(target["id"])["total"], 2)
        self.assertEqual(prompt.list_prompt_gallery(target["id"], variant_id="__unassigned__")["total"], 2)
        source_after_move = next(item for item in prompt.list_prompts() if item["id"] == source["id"])
        self.assertNotIn(name, source_after_move["galleryVariants"])
        with self.assertRaises(ValueError):
            prompt.move_gallery_image(target["id"], moved["name"], target["id"])
        with self.assertRaises(KeyError):
            prompt.move_gallery_image(target["id"], moved["name"], "missing")

    def test_move_gallery_image_to_variant_in_same_or_other_prompt(self):
        category = prompt.create_category("写作")
        story = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        source = prompt.create_prompt(category["id"], story["id"], "来源")
        target = prompt.create_prompt(category["id"], story["id"], "目标")
        _, source_variant = prompt.create_variant(source["id"], name="来源变体")
        _, target_variant = prompt.create_variant(target["id"], name="目标变体")
        buffer = BytesIO()
        Image.new("RGB", (160, 100), "#6547d8").save(buffer, "PNG")
        filename = prompt.upload_gallery_images(source["id"], [("scene", ".png", buffer.getvalue())], source["activeVariantId"])[0]["name"]
        original = prompt.get_gallery_image_path(source["id"], filename)
        compressed = prompt_thumbnails.compressed_gallery_path(source["id"], filename)
        thumbnail = prompt_thumbnails.gallery_thumbnail_path(source["id"], filename)

        reassigned = prompt.move_gallery_image(source["id"], filename, source["id"], source_variant["id"])
        self.assertEqual(reassigned["variantId"], source_variant["id"])
        self.assertTrue(original.is_file())
        self.assertTrue(compressed.is_file())
        self.assertTrue(thumbnail.is_file())
        self.assertEqual(prompt.list_prompt_gallery(source["id"], variant_id=source_variant["id"])["total"], 1)
        with self.assertRaises(ValueError):
            prompt.move_gallery_image(source["id"], filename, source["id"], source_variant["id"])
        with self.assertRaises(KeyError):
            prompt.move_gallery_image(source["id"], filename, target["id"], source_variant["id"])
        self.assertTrue(original.is_file())

        moved = prompt.move_gallery_image(source["id"], filename, target["id"], target_variant["id"])
        self.assertEqual(moved["variantId"], target_variant["id"])
        self.assertFalse(original.exists())
        self.assertFalse(compressed.exists())
        self.assertFalse(thumbnail.exists())
        self.assertTrue(prompt.get_gallery_image_path(target["id"], moved["name"]).is_file())
        self.assertEqual(prompt.list_prompt_gallery(target["id"], variant_id=target_variant["id"])["total"], 1)
        self.assertEqual(prompt.list_prompt_gallery(target["id"], variant_id="__unassigned__")["total"], 0)
        source_after_move = next(item for item in prompt.list_prompts() if item["id"] == source["id"])
        self.assertNotIn(filename, source_after_move["galleryVariants"])

    def test_move_gallery_image_rolls_back_when_derivative_move_fails(self):
        category = prompt.create_category("写作")
        storyline = prompt.create_prompt(category["id"], None, "主线", prompt_type="storyline")
        source = prompt.create_prompt(category["id"], storyline["id"], "来源")
        target = prompt.create_prompt(category["id"], storyline["id"], "目标")
        buffer = BytesIO()
        Image.new("RGB", (160, 100), "#6547d8").save(buffer, "PNG")
        name = prompt.upload_gallery_images(source["id"], [("scene", ".png", buffer.getvalue())])[0]["name"]
        original = prompt.get_gallery_image_path(source["id"], name)
        compressed = prompt_thumbnails.compressed_gallery_path(source["id"], name)
        thumbnail = prompt_thumbnails.gallery_thumbnail_path(source["id"], name)
        actual_rename = Path.rename

        def fail_compressed_move(path, destination):
            if path == compressed:
                raise OSError("simulated move failure")
            return actual_rename(path, destination)

        with patch.object(Path, "rename", fail_compressed_move):
            with self.assertRaises(OSError):
                prompt.move_gallery_image(source["id"], name, target["id"])

        self.assertTrue(original.is_file())
        self.assertTrue(compressed.is_file())
        self.assertTrue(thumbnail.is_file())
        self.assertEqual(prompt.list_prompt_gallery(target["id"])["total"], 0)

    def test_batch_move_gallery_images_reports_partial_success_and_skips(self):
        category = prompt.create_category("写作")
        source = prompt.create_prompt(category["id"], None, "来源")
        target = prompt.create_prompt(category["id"], None, "目标")
        buffer = BytesIO()
        Image.new("RGB", (160, 100), "#6547d8").save(buffer, "PNG")
        names = [item["name"] for item in prompt.upload_gallery_images(
            source["id"], [(f"scene-{index}", ".png", buffer.getvalue()) for index in range(2)]
        )]
        result = prompt.move_gallery_images(source["id"], names + ["missing.png"], target["id"])
        self.assertEqual(len(result["moved"]), 2)
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["failed"][0]["name"], "missing.png")
        self.assertEqual(prompt.list_prompt_gallery(source["id"])["total"], 0)
        self.assertEqual(prompt.list_prompt_gallery(target["id"])["total"], 2)

        variant_id = target["activeVariantId"]
        reassigned = prompt.move_gallery_images(target["id"], [item["name"] for item in result["moved"]], target["id"], variant_id)
        self.assertEqual(len(reassigned["moved"]), 2)
        retry = prompt.move_gallery_images(target["id"], [item["name"] for item in result["moved"]], target["id"], variant_id)
        self.assertEqual(len(retry["skipped"]), 2)
        self.assertEqual(retry["failed"], [])


if __name__ == "__main__":
    unittest.main()

"""Prompt 与图片相关业务逻辑。"""

import os
import re
import shutil
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import (
    IMAGE_EXTENSIONS,
    PROMPT_COMPRESSED_IMAGES_DIR,
    PROMPT_IMAGES_DIR,
    PROMPT_THUMBNAILS_DIR,
    PROMPTS_FILE,
)
from services.prompt_thumbnails import (
    compressed_cover_path,
    compressed_gallery_path,
    cover_thumbnail_path,
    delete_cover_derivatives,
    delete_gallery_derivatives,
    ensure_cover_derivatives,
    ensure_gallery_derivatives,
    gallery_thumbnail_path,
)
from services.storage import (
    IMAGE_MAX_FILE_SIZE,
    atomic_write_bytes,
    path_lock,
    read_json_file,
    safe_join,
    validate_filename,
    validate_id,
    write_json_file,
)


# ========== ID 生成 ==========


def new_id() -> str:
    """生成短ID。"""
    return datetime.now().strftime("%Y%m%d%H%M%S%f") + os.urandom(3).hex()


# ========== Prompt 数据读写 ==========


def _empty_prompts_data() -> dict:
    return {"categories": [], "prompts": []}


def _normalize_prompts_data(data: dict) -> dict:
    data.setdefault("categories", [])
    data.setdefault("prompts", [])
    for prompt in data["prompts"]:
        prompt.setdefault("type", "standard")
        prompt.setdefault("timeline", [])
        prompt.setdefault("graph", {"nodes": [], "edges": []})
        if prompt["type"] == "standard":
            variants = prompt.get("variants")
            if not isinstance(variants, list) or not variants:
                variants = [{
                    "id": f"{prompt['id']}-v1",
                    "name": "初始版本",
                    "content": prompt.get("content") or "",
                    "createdAt": prompt.get("createdAt"),
                    "updatedAt": prompt.get("updatedAt"),
                }]
                prompt["variants"] = variants
            if prompt.get("activeVariantId") not in {item.get("id") for item in variants}:
                prompt["activeVariantId"] = variants[0]["id"]
            prompt["content"] = next(
                item.get("content") or "" for item in variants
                if item.get("id") == prompt["activeVariantId"]
            )
            if not isinstance(prompt.get("galleryVariants"), dict):
                prompt["galleryVariants"] = {}
    # 兼容旧数据：原先故事线通过 graph 引用 Prompt。读取时将这些
    # 引用折算为明确的父子关系，不需要一次性改写用户数据文件。
    storylines = {
        prompt["id"]: prompt for prompt in data["prompts"]
        if prompt.get("type") == "storyline"
    }
    inferred_parents = {}
    for storyline in storylines.values():
        for node in storyline.get("graph", {}).get("nodes", []):
            if isinstance(node, dict) and node.get("promptId"):
                inferred_parents.setdefault(str(node["promptId"]), storyline["id"])
    for prompt in data["prompts"]:
        if prompt.get("type") == "storyline":
            prompt["storylineId"] = None
            continue
        storyline_id = prompt.get("storylineId") or inferred_parents.get(prompt["id"])
        parent = storylines.get(storyline_id)
        prompt["storylineId"] = (
            storyline_id
            if parent and parent.get("categoryId") == prompt.get("categoryId")
            else None
        )
    return data


def _load_prompts_unlocked() -> dict:
    if not PROMPTS_FILE.exists():
        return _empty_prompts_data()
    data = read_json_file(PROMPTS_FILE, None)
    if not isinstance(data, dict) or not isinstance(data.get("prompts", []), list):
        raise OSError("Prompt 数据无法读取，已停止写入")
    return _normalize_prompts_data(data)


def read_prompts_data() -> dict:
    """读取 prompt 数据，结构: { categories: [...], prompts: [...] }"""
    with path_lock(PROMPTS_FILE):
        return _load_prompts_unlocked()


def write_prompts_data(data: dict):
    with path_lock(PROMPTS_FILE):
        write_json_file(PROMPTS_FILE, data)


@contextmanager
def _prompts_rw():
    """Lock prompts.json for a full read-modify-write cycle."""
    with path_lock(PROMPTS_FILE):
        data = _load_prompts_unlocked()
        yield data
        write_json_file(PROMPTS_FILE, data)


def prune_story_graph_references(data: dict, removed_prompt_ids: set[str]):
    """Remove deleted Prompt references and their connected edges from story graphs."""
    if not removed_prompt_ids:
        return
    for prompt in data.get("prompts", []):
        graph = prompt.get("graph")
        if not isinstance(graph, dict):
            continue
        removed_node_ids = {
            str(node.get("id"))
            for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("promptId") in removed_prompt_ids
        }
        if not removed_node_ids:
            continue
        graph["nodes"] = [
            node for node in graph.get("nodes", [])
            if str(node.get("id")) not in removed_node_ids
        ]
        graph["edges"] = [
            edge for edge in graph.get("edges", [])
            if str(edge.get("source")) not in removed_node_ids
            and str(edge.get("target")) not in removed_node_ids
        ]


# ========== 类目操作 ==========


def list_categories() -> list[dict]:
    data = read_prompts_data()
    return data["categories"]


def create_category(name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("类目名称不能为空")
    with _prompts_rw() as data:
        if any(c["name"] == name for c in data["categories"]):
            raise ValueError(f"类目「{name}」已存在")
        category = {
            "id": new_id(),
            "name": name,
            "createdAt": datetime.now().isoformat(),
        }
        data["categories"].append(category)
        return category


def update_category(category_id: str, name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("类目名称不能为空")
    category_id = validate_id(category_id, "类目 ID")
    with _prompts_rw() as data:
        cat = next((c for c in data["categories"] if c["id"] == category_id), None)
        if not cat:
            raise KeyError("类目不存在")
        if any(c["name"] == name and c["id"] != category_id for c in data["categories"]):
            raise ValueError(f"类目「{name}」已存在")
        cat["name"] = name
        return cat


def delete_category(category_id: str):
    category_id = validate_id(category_id, "类目 ID")
    with _prompts_rw() as data:
        new_cats = [c for c in data["categories"] if c["id"] != category_id]
        if len(new_cats) == len(data["categories"]):
            raise KeyError("类目不存在")
        data["categories"] = new_cats
        removed_prompt_ids = {p["id"] for p in data["prompts"] if p["categoryId"] == category_id}
        data["prompts"] = [p for p in data["prompts"] if p["categoryId"] != category_id]
        prune_story_graph_references(data, removed_prompt_ids)
    for removed_id in removed_prompt_ids:
        _delete_prompt_assets(removed_id)


# ========== Prompt 操作 ==========


def _activity_revision() -> str:
    try:
        stamp = PROMPTS_FILE.stat()
        return f"{stamp.st_mtime_ns}-{stamp.st_size}"
    except FileNotFoundError:
        return "empty"


def activity_state(revision: str = "", change=None) -> dict:
    with path_lock(PROMPTS_FILE):
        current = _activity_revision()
        if not change and current == revision:
            return {"revision": current}
        data = _load_prompts_unlocked()
        if change:
            if change.action == "clear":
                for item in data["prompts"]:
                    item.pop("usage", None)
            else:
                item = next((p for p in data["prompts"] if p["id"] == change.promptId), None)
                if not item:
                    raise KeyError("Prompt 不存在")
                if change.action == "use":
                    if not change.eventId:
                        raise ValueError("缺少使用记录标识")
                    if change.variantId and not any(v["id"] == change.variantId for v in item.get("variants", [])):
                        raise ValueError("所选变体已删除，请刷新后重试")
                    usage = item.setdefault("usage", {})
                    events = usage.get("recentEvents", [])
                    if change.eventId not in events:
                        usage.update(
                            count=usage.get("count", 0) + 1,
                            lastUsedAt=datetime.now(timezone.utc).isoformat(),
                            variantId=change.variantId,
                            recentEvents=[change.eventId, *events[:63]],
                        )
                else:
                    item["favorite"] = change.action == "favorite"
            # Activity is independent of prompt text, manual ordering and updatedAt.
            write_json_file(PROMPTS_FILE, data)
            current = _activity_revision()
        activities = {}
        for item in data["prompts"]:
            usage = item.get("usage") or {}
            if item.get("favorite") or usage:
                activities[item["id"]] = {
                    "favorite": bool(item.get("favorite")),
                    "count": usage.get("count", 0),
                    "lastUsedAt": usage.get("lastUsedAt"),
                    "variantId": usage.get("variantId"),
                }
        return {"revision": current, "activities": activities}


def list_prompts(category_id: Optional[str] = None) -> list[dict]:
    data = read_prompts_data()
    prompts = data["prompts"]
    if category_id is not None:
        prompts = [p for p in prompts if p["categoryId"] == category_id]
    # 按 order 字段排序，没有 order 的按 createdAt 排序
    prompts.sort(key=lambda p: p.get("order", 999999) if p.get("order") is not None else 999999)
    return prompts


def normalize_timeline(items) -> list[dict]:
    normalized = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        normalized.append({
            "id": str(item.get("id") or new_id()),
            "time": str(item.get("time") or "").strip(),
            "title": str(item.get("title") or "").strip(),
            "content": str(item.get("content") or ""),
        })
    return normalized


def normalize_story_graph(graph) -> dict:
    if not isinstance(graph, dict):
        return {"nodes": [], "edges": []}

    nodes = []
    node_ids = set()
    prompt_ids = set()
    for item in graph.get("nodes") or []:
        if not isinstance(item, dict) or not str(item.get("promptId") or "").strip():
            continue
        node_id = str(item.get("id") or new_id())
        prompt_id = str(item["promptId"])
        if node_id in node_ids or prompt_id in prompt_ids:
            continue
        node_ids.add(node_id)
        prompt_ids.add(prompt_id)
        nodes.append({"id": node_id, "promptId": prompt_id})

    edges = []
    edge_pairs = set()
    adjacency = {node_id: [] for node_id in node_ids}

    def has_path(start: str, goal: str) -> bool:
        stack = [start]
        seen = set()
        while stack:
            current = stack.pop()
            if current == goal:
                return True
            if current in seen:
                continue
            seen.add(current)
            stack.extend(adjacency.get(current, []))
        return False

    for item in graph.get("edges") or []:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "")
        target = str(item.get("target") or "")
        pair = (source, target)
        if (
            source not in node_ids
            or target not in node_ids
            or source == target
            or pair in edge_pairs
            or has_path(target, source)
        ):
            continue
        edge_pairs.add(pair)
        adjacency[source].append(target)
        edges.append({
            "id": str(item.get("id") or new_id()),
            "source": source,
            "target": target,
            "label": str(item.get("label") or "").strip(),
        })
    return {"nodes": nodes, "edges": edges}


def create_prompt(
    category_id: str,
    storyline_id: Optional[str],
    title: str,
    description: str = "",
    content: str = "",
    prompt_type: str = "standard",
    timeline=None,
    graph=None,
) -> dict:
    title = title.strip()
    if not title:
        raise ValueError("标题不能为空")
    category_id = validate_id(category_id, "类目 ID")
    with _prompts_rw() as data:
        if not any(c["id"] == category_id for c in data["categories"]):
            raise KeyError("所属类目不存在")
        normalized_type = "storyline" if prompt_type == "storyline" else "standard"
        if normalized_type == "standard":
            storyline_id = storyline_id or None
            if storyline_id is not None:
                storyline_id = validate_id(storyline_id, "故事线 ID")
                parent = next((p for p in data["prompts"] if p["id"] == storyline_id), None)
                if not parent or parent.get("type") != "storyline":
                    raise KeyError("所属故事线不存在")
                if parent.get("categoryId") != category_id:
                    raise ValueError("故事线与 Prompt 必须位于同一类目")
        else:
            storyline_id = None
        now = datetime.now().isoformat()
        prompt = {
            "id": new_id(),
            "categoryId": category_id,
            "title": title,
            "description": description,
            "content": content,
            "type": normalized_type,
            "storylineId": storyline_id,
            "timeline": normalize_timeline(timeline),
            "graph": normalize_story_graph(graph),
            "createdAt": now,
            "updatedAt": now,
        }
        if normalized_type == "standard":
            first_variant_id = f"{prompt['id']}-v1"
            prompt["variants"] = [{
                "id": first_variant_id, "name": "初始版本", "content": content,
                "createdAt": now, "updatedAt": now,
            }]
            prompt["activeVariantId"] = first_variant_id
            prompt["galleryVariants"] = {}
        data["prompts"].append(prompt)
        return prompt


def move_prompts(prompt_ids: list[str], category_id: str) -> dict:
    """Validate the whole batch before atomically moving roots and their children."""
    category_id = validate_id(category_id, "类目 ID")
    selected_ids = set(validate_id(item, "Prompt ID") for item in prompt_ids)
    if not selected_ids:
        raise ValueError("请至少选择一个 Prompt 或故事线")
    with _prompts_rw() as data:
        if not any(cat["id"] == category_id for cat in data["categories"]):
            raise KeyError("目标类目不存在")
        by_id = {item["id"]: item for item in data["prompts"]}
        if selected_ids - by_id.keys():
            raise KeyError("部分 Prompt 已不存在，请刷新后重试")
        selected = [by_id[item_id] for item_id in selected_ids]
        for item in selected:
            if (item["categoryId"] != category_id and item.get("storylineId")
                    and item["storylineId"] not in selected_ids):
                raise ValueError("故事线内的 Prompt 请随故事线整体迁移；单独迁移需先从故事线中移出")
        moving_story_ids = {
            item["id"] for item in selected
            if item["type"] == "storyline" and item["categoryId"] != category_id
        }
        moving = [
            item for item in data["prompts"]
            if item["categoryId"] != category_id
            and (item["id"] in selected_ids or item.get("storylineId") in moving_story_ids)
        ]
        # Append each root type after the existing target roots. Child order stays intact.
        next_orders = {}
        for kind in ("storyline", "standard"):
            orders = [
                item["order"] for item in data["prompts"]
                if item["categoryId"] == category_id and item["type"] == kind
                and not item.get("storylineId") and isinstance(item.get("order"), int)
            ]
            next_orders[kind] = max([999999, *orders]) + 1
        now = datetime.now().isoformat()
        for item in sorted(moving, key=lambda item: item.get("order") if isinstance(item.get("order"), int) else 999999):
            if not item.get("storylineId"):
                item["order"] = next_orders[item["type"]]
                next_orders[item["type"]] += 1
            item["categoryId"] = category_id
            item["updatedAt"] = now
        moved_ids = {item["id"] for item in moving}
        return {
            "prompts": moving,
            "skippedIds": [item["id"] for item in selected if item["id"] not in moved_ids],
        }


def update_prompt(prompt_id: str, **fields) -> dict:
    prompt_id = validate_id(prompt_id, "Prompt ID")
    with _prompts_rw() as data:
        prompt = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
        if not prompt:
            raise KeyError("Prompt 不存在")
        current_category_id = prompt["categoryId"]
        if "categoryId" in fields and fields["categoryId"] is not None:
            category_id = validate_id(fields["categoryId"], "类目 ID")
            if not any(c["id"] == category_id for c in data["categories"]):
                raise KeyError("所属类目不存在")
            if category_id != current_category_id:
                if prompt.get("type") == "storyline":
                    # 故事线与直属 Prompt 必须同类目；在同一次读写中整体迁移。
                    now = datetime.now().isoformat()
                    for child in data["prompts"]:
                        if child.get("storylineId") == prompt_id:
                            child["categoryId"] = category_id
                            child["updatedAt"] = now
                    target_orders = [
                        item.get("order", 999999) for item in data["prompts"]
                        if item["id"] != prompt_id and item.get("type") == "storyline"
                        and item.get("categoryId") == category_id
                        and isinstance(item.get("order", 999999), int)
                    ]
                    prompt["order"] = max([999999, *target_orders]) + 1
                else:
                    if prompt.get("storylineId"):
                        raise ValueError("请先从故事线中移出 Prompt，再移动到其他类目")
                    if fields.get("storylineId"):
                        raise ValueError("请先将无故事线 Prompt 移至目标类目，再选择故事线")
            prompt["categoryId"] = category_id
        if "title" in fields and fields["title"] is not None:
            title = fields["title"].strip()
            if not title:
                raise ValueError("标题不能为空")
            prompt["title"] = title
        if "description" in fields and fields["description"] is not None:
            prompt["description"] = fields["description"]
        if prompt.get("type") == "standard" and (
            fields.get("content") is not None or fields.get("variantName") is not None
        ):
            variant_id = fields.get("variantId") or prompt["activeVariantId"]
            variant_id = validate_id(variant_id, "变体 ID")
            variant = next((item for item in prompt["variants"] if item["id"] == variant_id), None)
            if not variant:
                raise KeyError("变体不存在")
            if fields.get("variantName") is not None:
                name = fields["variantName"].strip()
                if not name:
                    raise ValueError("变体名称不能为空")
                variant["name"] = name
            if fields.get("content") is not None:
                variant["content"] = fields["content"]
            variant["updatedAt"] = datetime.now().isoformat()
            if variant_id == prompt["activeVariantId"]:
                prompt["content"] = variant["content"]
        elif "content" in fields and fields["content"] is not None:
            prompt["content"] = fields["content"]
        if "type" in fields and fields["type"] is not None:
            prompt["type"] = "storyline" if fields["type"] == "storyline" else "standard"
        if prompt["type"] == "storyline":
            prompt["storylineId"] = None
        elif "storylineId" in fields:
            storyline_id = fields["storylineId"] or None
            if storyline_id is None:
                if prompt.get("storylineId") and any(
                    node.get("promptId") == prompt_id
                    for story in data["prompts"] if story.get("type") == "storyline"
                    for node in (story.get("graph") or {}).get("nodes", [])
                    if isinstance(node, dict)
                ):
                    raise ValueError("请先在故事路线图中手动移除该 Prompt 节点，再设为无故事线")
                prompt["storylineId"] = None
            else:
                storyline_id = validate_id(storyline_id, "故事线 ID")
                parent = next((p for p in data["prompts"] if p["id"] == storyline_id), None)
                if not parent or parent.get("type") != "storyline":
                    raise KeyError("所属故事线不存在")
                if parent.get("categoryId") != prompt["categoryId"]:
                    raise ValueError("故事线与 Prompt 必须位于同一类目")
                if prompt.get("storylineId") != storyline_id:
                    prune_story_graph_references(data, {prompt_id})
                prompt["storylineId"] = storyline_id
        if "timeline" in fields and fields["timeline"] is not None:
            prompt["timeline"] = normalize_timeline(fields["timeline"])
        if "graph" in fields and fields["graph"] is not None:
            graph = normalize_story_graph(fields["graph"])
            if prompt.get("type") == "storyline":
                allowed_ids = {
                    item["id"] for item in data["prompts"]
                    if item.get("storylineId") == prompt_id
                }
                graph["nodes"] = [node for node in graph["nodes"] if node["promptId"] in allowed_ids]
                node_ids = {node["id"] for node in graph["nodes"]}
                graph["edges"] = [
                    edge for edge in graph["edges"]
                    if edge["source"] in node_ids and edge["target"] in node_ids
                ]
            prompt["graph"] = graph
        prompt["updatedAt"] = datetime.now().isoformat()
        return prompt


def create_variant(prompt_id: str, source_variant_id: Optional[str] = None, name: Optional[str] = None) -> dict:
    prompt_id = validate_id(prompt_id, "Prompt ID")
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if not prompt or prompt.get("type") != "standard":
            raise KeyError("Prompt 不存在")
        source_id = validate_id(source_variant_id or prompt["activeVariantId"], "变体 ID")
        source = next((item for item in prompt["variants"] if item["id"] == source_id), None)
        if not source:
            raise KeyError("来源变体不存在")
        variant_name = (name or f"变体 {len(prompt['variants']) + 1}").strip()
        if not variant_name:
            raise ValueError("变体名称不能为空")
        now = datetime.now().isoformat()
        variant = {
            "id": new_id(), "name": variant_name, "content": source.get("content") or "",
            "createdAt": now, "updatedAt": now,
        }
        prompt["variants"].append(variant)
        prompt["updatedAt"] = now
        return prompt, variant


def reorder_variants(prompt_id: str, ordered_ids: list[str]) -> dict:
    """按给定的完整 ID 顺序排列变体，不更改默认变体及图片关联。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if not prompt or prompt.get("type") != "standard":
            raise KeyError("Prompt 不存在")
        variants = prompt["variants"]
        by_id = {item["id"]: item for item in variants}
        if len(ordered_ids) != len(variants) or len(set(ordered_ids)) != len(ordered_ids) or set(ordered_ids) != set(by_id):
            raise ValueError("变体排序必须包含当前 Prompt 的全部变体，且不能重复")
        if ordered_ids != [item["id"] for item in variants]:
            prompt["variants"] = [by_id[variant_id] for variant_id in ordered_ids]
            prompt["updatedAt"] = datetime.now().isoformat()
        return prompt


def activate_variant(prompt_id: str, variant_id: str) -> dict:
    prompt_id = validate_id(prompt_id, "Prompt ID")
    variant_id = validate_id(variant_id, "变体 ID")
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if not prompt or prompt.get("type") != "standard":
            raise KeyError("Prompt 不存在")
        variant = next((item for item in prompt["variants"] if item["id"] == variant_id), None)
        if not variant:
            raise KeyError("变体不存在")
        prompt["activeVariantId"] = variant_id
        prompt["content"] = variant.get("content") or ""
        prompt["updatedAt"] = datetime.now().isoformat()
        return prompt


def delete_variant(prompt_id: str, variant_id: str) -> dict:
    prompt_id = validate_id(prompt_id, "Prompt ID")
    variant_id = validate_id(variant_id, "变体 ID")
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if not prompt or prompt.get("type") != "standard":
            raise KeyError("Prompt 不存在")
        if len(prompt["variants"]) <= 1:
            raise ValueError("至少保留一个变体")
        remaining = [item for item in prompt["variants"] if item["id"] != variant_id]
        if len(remaining) == len(prompt["variants"]):
            raise KeyError("变体不存在")
        prompt["variants"] = remaining
        if prompt["activeVariantId"] == variant_id:
            prompt["activeVariantId"] = remaining[0]["id"]
            prompt["content"] = remaining[0].get("content") or ""
        prompt["galleryVariants"] = {
            filename: linked_id for filename, linked_id in prompt["galleryVariants"].items()
            if linked_id != variant_id
        }
        prompt["updatedAt"] = datetime.now().isoformat()
        return prompt


def _delete_prompt_assets(prompt_id: str) -> None:
    """删除一个 Prompt 的原图、压缩图和缩略图。"""
    if PROMPT_IMAGES_DIR.exists():
        for image in PROMPT_IMAGES_DIR.glob(f"{prompt_id}.*"):
            try:
                image.unlink()
            except OSError:
                pass
    gallery_dir = prompt_gallery_dir(prompt_id)
    if gallery_dir.exists():
        shutil.rmtree(gallery_dir, ignore_errors=True)
    delete_cover_derivatives(prompt_id)
    for derivative_dir in (
        safe_join(PROMPT_COMPRESSED_IMAGES_DIR, prompt_id),
        safe_join(PROMPT_THUMBNAILS_DIR, "gallery", prompt_id),
    ):
        if derivative_dir.exists():
            shutil.rmtree(derivative_dir, ignore_errors=True)


def delete_prompt(prompt_id: str):
    prompt_id = validate_id(prompt_id, "Prompt ID")
    with _prompts_rw() as data:
        target = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
        removed_ids = {prompt_id}
        if target and target.get("type") == "storyline":
            removed_ids.update(
                p["id"] for p in data["prompts"] if p.get("storylineId") == prompt_id
            )
        new_prompts = [p for p in data["prompts"] if p["id"] not in removed_ids]
        if len(new_prompts) == len(data["prompts"]):
            raise KeyError("Prompt 不存在")
        data["prompts"] = new_prompts
        prune_story_graph_references(data, removed_ids)
    for removed_id in removed_ids:
        _delete_prompt_assets(removed_id)


def reorder_prompts(category_id: str, ordered_ids: list[str], storyline_id: Optional[str] = None):
    """更新类目或故事线内 prompt 的排序顺序。"""
    category_id = validate_id(category_id, "类目 ID")
    with path_lock(PROMPTS_FILE):
        data = _load_prompts_unlocked()
        if not any(c["id"] == category_id for c in data["categories"]):
            raise KeyError("类目不存在")
        order_map = {pid: idx for idx, pid in enumerate(ordered_ids)}
        changed = False
        for p in data["prompts"]:
            if (
                p["categoryId"] == category_id
                and p.get("storylineId") == storyline_id
                and p["id"] in order_map
            ):
                new_order = order_map[p["id"]]
                if p.get("order") != new_order:
                    p["order"] = new_order
                    changed = True
        if changed:
            write_json_file(PROMPTS_FILE, data)


# ========== Prompt 图片操作 ==========


def prompt_image_path(prompt_id: str) -> Optional[Path]:
    """查找 prompt 对应的图片文件（任意扩展名）。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    if not PROMPT_IMAGES_DIR.exists():
        return None
    for f in PROMPT_IMAGES_DIR.iterdir():
        if f.is_file() and f.stem == prompt_id and f.suffix.lower() in IMAGE_EXTENSIONS:
            return f
    return None


def upload_prompt_image(prompt_id: str, suffix: str, content: bytes) -> dict:
    """为 prompt 上传图片，并生成压缩图与缩略图。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    if len(content) > IMAGE_MAX_FILE_SIZE:
        raise ValueError(f"文件过大，上限 {IMAGE_MAX_FILE_SIZE // (1024 * 1024)}MB")
    if suffix.lower() not in IMAGE_EXTENSIONS:
        raise ValueError(f"不支持的图片格式: {suffix}")

    with _prompts_rw() as data:
        prompt = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
        if not prompt:
            raise KeyError("Prompt 不存在")

        PROMPT_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        existing = None
        for f in PROMPT_IMAGES_DIR.iterdir():
            if f.is_file() and f.stem == prompt_id and f.suffix.lower() in IMAGE_EXTENSIONS:
                existing = f
                break
        if existing and existing.exists():
            existing.unlink()

        target = safe_join(PROMPT_IMAGES_DIR, f"{prompt_id}{suffix.lower()}")
        atomic_write_bytes(target, content)
        prompt["hasImage"] = True
        prompt["imageName"] = target.name
        prompt["updatedAt"] = datetime.now().isoformat()
        prompt["imageVersion"] = new_id()
        result = {"imageName": target.name, "imageVersion": prompt["imageVersion"]}
    ensure_cover_derivatives(prompt_id, target, force=True)
    return result


def prompt_thumbnail_path(prompt_id: str) -> Optional[Path]:
    """获取封面缩略图；旧数据缺失时按需生成。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    thumbnail = cover_thumbnail_path(prompt_id)
    if thumbnail.is_file():
        return thumbnail
    original = prompt_image_path(prompt_id)
    if not original:
        return None
    return ensure_cover_derivatives(prompt_id, original) or original


def prompt_preview_path(prompt_id: str) -> Optional[Path]:
    """获取全分辨率 WebP 压缩预览图。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    compressed = compressed_cover_path(prompt_id)
    if compressed.is_file():
        return compressed
    original = prompt_image_path(prompt_id)
    if not original:
        return None
    ensure_cover_derivatives(prompt_id, original)
    return compressed if compressed.is_file() else original


def set_cover_from_gallery(prompt_id: str, filename: str) -> dict:
    """用效果图库中的一张图片替换封面，并删除旧封面。图库原图保留。"""
    source = get_gallery_image_path(prompt_id, filename)
    content = source.read_bytes()
    return upload_prompt_image(prompt_id, source.suffix, content)


def delete_prompt_image(prompt_id: str):
    """删除 prompt 的图片。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    img = prompt_image_path(prompt_id)
    if not img or not img.exists():
        raise FileNotFoundError("图片不存在")
    img.unlink()
    delete_cover_derivatives(prompt_id)
    with _prompts_rw() as data:
        prompt = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
        if prompt:
            prompt["hasImage"] = False
            prompt.pop("imageName", None)
            prompt.pop("imageVersion", None)
            prompt["updatedAt"] = datetime.now().isoformat()


# ========== Prompt 图库操作 ==========


def prompt_gallery_dir(prompt_id: str) -> Path:
    """获取 prompt 图库目录。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    return safe_join(PROMPT_IMAGES_DIR, prompt_id)


def list_gallery_files(prompt_id: str) -> list[Path]:
    """列出 prompt 图库目录下的所有图片文件，按文件名排序。"""
    gallery_dir = prompt_gallery_dir(prompt_id)
    if not gallery_dir.exists():
        return []
    files = [
        f for f in gallery_dir.iterdir()
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS
    ]
    files.sort(key=lambda f: f.name)
    return files


def list_prompt_gallery(prompt_id: str, page: int = 1, page_size: int = 10, variant_id: Optional[str] = None) -> dict:
    """分页获取 prompt 图库列表。"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    data = read_prompts_data()
    prompt = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
    if not prompt:
        raise KeyError("Prompt 不存在")

    links = prompt.get("galleryVariants") or {}
    if variant_id and variant_id != "__unassigned__":
        variant_id = validate_id(variant_id, "变体 ID")
        if variant_id not in {item["id"] for item in prompt.get("variants", [])}:
            raise KeyError("变体不存在")
    files = list_gallery_files(prompt_id)
    if variant_id == "__unassigned__":
        files = [item for item in files if not links.get(item.name)]
    elif variant_id:
        files = [item for item in files if links.get(item.name) == variant_id]
    total = len(files)
    start = (page - 1) * page_size
    end = start + page_size
    page_files = files[start:end]

    items = []
    for f in page_files:
        stat = f.stat()
        items.append({
            "name": f.name,
            "variantId": links.get(f.name),
            "url": f"/api/prompts/{prompt_id}/gallery/{f.name}",
            "previewUrl": f"/api/prompts/{prompt_id}/gallery/{f.name}/preview?v={stat.st_mtime_ns}",
            "thumbnailUrl": f"/api/prompts/{prompt_id}/gallery/{f.name}/thumbnail?v={stat.st_mtime_ns}",
            "size": stat.st_size,
            "mtime": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "pageSize": page_size,
        "hasMore": end < total,
    }


def upload_gallery_images(prompt_id: str, files: list[tuple[str, str, bytes]], variant_id: Optional[str] = None) -> list[dict]:
    """批量上传图片到 prompt 图库。files: [(filename, suffix, content), ...]"""
    prompt_id = validate_id(prompt_id, "Prompt ID")
    data = read_prompts_data()
    prompt = next((p for p in data["prompts"] if p["id"] == prompt_id), None)
    if not prompt:
        raise KeyError("Prompt 不存在")
    if variant_id:
        variant_id = validate_id(variant_id, "变体 ID")
        if variant_id not in {item["id"] for item in prompt.get("variants", [])}:
            raise KeyError("变体不存在")

    gallery_dir = prompt_gallery_dir(prompt_id)
    gallery_dir.mkdir(parents=True, exist_ok=True)

    uploaded = []
    for stem, suffix, content in files:
        suffix = suffix.lower()
        if suffix not in IMAGE_EXTENSIONS:
            continue
        if len(content) > IMAGE_MAX_FILE_SIZE:
            raise ValueError(f"文件过大，上限 {IMAGE_MAX_FILE_SIZE // (1024 * 1024)}MB")
        safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem.strip()) or "image"
        safe_stem = safe_stem.strip("._") or "image"
        target_name = validate_filename(f"{safe_stem}{suffix}")
        target = safe_join(gallery_dir, target_name)
        counter = 1
        while target.exists():
            target_name = validate_filename(f"{safe_stem}_{counter}{suffix}")
            target = safe_join(gallery_dir, target_name)
            counter += 1
        atomic_write_bytes(target, content)
        ensure_gallery_derivatives(prompt_id, target.name, target, force=True)
        stat = target.stat()
        uploaded.append({
            "name": target.name,
            "url": f"/api/prompts/{prompt_id}/gallery/{target.name}",
            "size": stat.st_size,
        })
    if variant_id and uploaded:
        with _prompts_rw() as data:
            current = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
            if current and variant_id in {item["id"] for item in current.get("variants", [])}:
                current.setdefault("galleryVariants", {}).update(
                    {item["name"]: variant_id for item in uploaded}
                )
    return uploaded


def set_gallery_image_variant(prompt_id: str, filename: str, variant_id: Optional[str]) -> Optional[str]:
    prompt_id = validate_id(prompt_id, "Prompt ID")
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if not prompt:
            raise KeyError("Prompt 不存在")
        original = get_gallery_image_path(prompt_id, filename)
        if variant_id is not None:
            variant_id = validate_id(variant_id, "变体 ID")
            if variant_id not in {item["id"] for item in prompt.get("variants", [])}:
                raise KeyError("变体不存在")
            prompt.setdefault("galleryVariants", {})[original.name] = variant_id
        else:
            prompt.setdefault("galleryVariants", {}).pop(original.name, None)
        return variant_id


def get_gallery_image_path(prompt_id: str, filename: str) -> Path:
    """获取图库图片路径，校验存在性与路径遍历。"""
    gallery_dir = prompt_gallery_dir(prompt_id)
    name = str(filename or "").strip()
    if (
        not name
        or name in {".", ".."}
        or Path(name).name != name
        or Path(name).suffix.lower() not in IMAGE_EXTENSIONS
    ):
        raise ValueError("非法文件名")
    fpath = safe_join(gallery_dir, name)
    if not fpath.exists() or not fpath.is_file():
        raise FileNotFoundError("图片不存在")
    return fpath


def get_gallery_thumbnail_path(prompt_id: str, filename: str) -> Path:
    """获取图库缩略图；旧数据缺失时按需生成。"""
    original = get_gallery_image_path(prompt_id, filename)
    thumbnail = gallery_thumbnail_path(prompt_id, filename)
    if thumbnail.is_file():
        return thumbnail
    generated = ensure_gallery_derivatives(prompt_id, filename, original)
    return generated or original


def get_gallery_preview_path(prompt_id: str, filename: str) -> Path:
    """获取图库全分辨率 WebP 压缩预览图。"""
    original = get_gallery_image_path(prompt_id, filename)
    compressed = compressed_gallery_path(prompt_id, filename)
    if compressed.is_file():
        return compressed
    ensure_gallery_derivatives(prompt_id, filename, original)
    return compressed if compressed.is_file() else original


def delete_gallery_image(prompt_id: str, filename: str):
    """删除 prompt 图库中的单张图片。"""
    fpath = get_gallery_image_path(prompt_id, filename)
    fpath.unlink()
    delete_gallery_derivatives(prompt_id, filename)
    with _prompts_rw() as data:
        prompt = next((item for item in data["prompts"] if item["id"] == prompt_id), None)
        if prompt:
            prompt.setdefault("galleryVariants", {}).pop(filename, None)


def move_gallery_image(source_prompt_id: str, filename: str, target_prompt_id: str, target_variant_id: Optional[str] = None) -> dict:
    """移动图库图片到 Prompt/变体；跨 Prompt 同名时重命名，失败时回滚。"""
    source_prompt_id = validate_id(source_prompt_id, "Prompt ID")
    target_prompt_id = validate_id(target_prompt_id, "目标 Prompt ID")

    with path_lock(PROMPTS_FILE):
        data = _load_prompts_unlocked()
        prompts_by_id = {item["id"]: item for item in data["prompts"]}
        if source_prompt_id not in prompts_by_id:
            raise KeyError("来源 Prompt 不存在")
        target_prompt = prompts_by_id.get(target_prompt_id)
        if not target_prompt or target_prompt.get("type") != "standard":
            raise KeyError("目标 Prompt 不存在")
        if target_variant_id is not None:
            target_variant_id = validate_id(target_variant_id, "目标变体 ID")
            if target_variant_id not in {item["id"] for item in target_prompt.get("variants", [])}:
                raise KeyError("目标变体不存在")

        original = get_gallery_image_path(source_prompt_id, filename)
        if source_prompt_id == target_prompt_id:
            links = target_prompt.setdefault("galleryVariants", {})
            if links.get(filename) == target_variant_id:
                raise ValueError("图片已位于目标变体")
            if target_variant_id is None:
                links.pop(filename, None)
            else:
                links[filename] = target_variant_id
            write_json_file(PROMPTS_FILE, data)
            return {
                "name": filename,
                "sourcePromptId": source_prompt_id,
                "targetPromptId": target_prompt_id,
                "variantId": target_variant_id,
                "url": f"/api/prompts/{target_prompt_id}/gallery/{filename}",
            }

        target_dir = prompt_gallery_dir(target_prompt_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", original.stem).strip("._") or "image"
        occupied_stems = {item.stem.casefold() for item in target_dir.iterdir() if item.is_file()}
        counter = 0
        while True:
            stem = safe_stem if counter == 0 else f"{safe_stem}_{counter}"
            target_name = validate_filename(f"{stem}{original.suffix.lower()}")
            target_original = safe_join(target_dir, target_name)
            target_compressed = compressed_gallery_path(target_prompt_id, target_name)
            target_thumbnail = gallery_thumbnail_path(target_prompt_id, target_name)
            if (
                stem.casefold() not in occupied_stems
                and not target_original.exists()
                and not target_compressed.exists()
                and not target_thumbnail.exists()
            ):
                break
            counter += 1

        paths = [
            (original, target_original),
            (compressed_gallery_path(source_prompt_id, filename), target_compressed),
            (gallery_thumbnail_path(source_prompt_id, filename), target_thumbnail),
        ]
        moved = []
        try:
            for source, target in paths:
                if source.is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source.rename(target)
                    moved.append((source, target))
            source_links = prompts_by_id[source_prompt_id].setdefault("galleryVariants", {})
            source_links.pop(filename, None)
            target_links = target_prompt.setdefault("galleryVariants", {})
            if target_variant_id is None:
                target_links.pop(target_name, None)
            else:
                target_links[target_name] = target_variant_id
            write_json_file(PROMPTS_FILE, data)
        except Exception:
            for source, target in reversed(moved):
                try:
                    target.rename(source)
                except OSError:
                    pass
            raise

        # 兼容旧图库：如果来源没有预先生成派生图，移动后在目标目录补齐。
        ensure_gallery_derivatives(target_prompt_id, target_name, target_original)

        return {
            "name": target_name,
            "sourcePromptId": source_prompt_id,
            "targetPromptId": target_prompt_id,
            "variantId": target_variant_id,
            "url": f"/api/prompts/{target_prompt_id}/gallery/{target_name}",
        }


def move_gallery_images(source_prompt_id: str, filenames: list[str], target_prompt_id: str, target_variant_id: Optional[str] = None) -> dict:
    """按图片逐一移动，返回成功、未变化及失败列表，允许部分成功。"""
    source_prompt_id = validate_id(source_prompt_id, "Prompt ID")
    target_prompt_id = validate_id(target_prompt_id, "目标 Prompt ID")
    with path_lock(PROMPTS_FILE):
        prompts = {item["id"]: item for item in _load_prompts_unlocked()["prompts"]}
        if source_prompt_id not in prompts:
            raise KeyError("来源 Prompt 不存在")
        target = prompts.get(target_prompt_id)
        if not target or target.get("type") != "standard":
            raise KeyError("目标 Prompt 不存在")
        if target_variant_id is not None:
            target_variant_id = validate_id(target_variant_id, "目标变体 ID")
            if target_variant_id not in {item["id"] for item in target.get("variants", [])}:
                raise KeyError("目标变体不存在")

    moved, skipped, failed = [], [], []
    for filename in filenames:
        try:
            moved.append(move_gallery_image(source_prompt_id, filename, target_prompt_id, target_variant_id))
        except ValueError as error:
            if str(error) == "图片已位于目标变体":
                skipped.append(filename)
            else:
                failed.append({"name": filename, "error": str(error)})
        except (KeyError, FileNotFoundError) as error:
            failed.append({"name": filename, "error": str(error)})
        except OSError:
            failed.append({"name": filename, "error": "文件移动失败"})
    return {"moved": moved, "skipped": skipped, "failed": failed}

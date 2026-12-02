"""元数据工具 query_paper_metadata（spec 9，可独立调用、不联网）。

从本地 papers/catalog.json 查询论文元数据：
- paper_id 缺省：返回全部；
- 指定 paper_id：返回单条，未知返回 E_UNKNOWN_PAPER；
- catalog 缺失/损坏返回 E_CATALOG_ERROR。
不触发检索、不调用大模型。
"""

from __future__ import annotations

import json
from pathlib import Path

from backend.config import load_config
from backend.errors import CatalogError, AppError, E_UNKNOWN_PAPER


_META_FIELDS = (
    "paper_id",
    "title",
    "authors",
    "year",
    "venue",
    "arxiv_id",
    "pdf_path",
)


def _read_catalog(catalog_path: Path | None = None) -> dict:
    if catalog_path is None:
        catalog_path = load_config().paths.catalog
    path = Path(catalog_path)
    if not path.exists():
        raise CatalogError(f"元数据目录不存在：{path}")
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise CatalogError(f"元数据目录无法解析：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("papers"), list):
        raise CatalogError("元数据目录结构非法：缺少 papers 列表")
    return data


def _project(entry: dict) -> dict:
    result = {}
    for field in _META_FIELDS:
        value = entry.get(field)
        if field == "authors":
            value = list(value) if isinstance(value, list) else []
        result[field] = value
    return result


def query_paper_metadata(
    paper_id: str | None = None,
    catalog_path: str | Path | None = None,
) -> dict:
    """查询论文元数据，返回 {ok, data, error}。"""
    try:
        catalog = _read_catalog(Path(catalog_path) if catalog_path else None)
    except CatalogError as exc:
        return {"ok": False, "data": None, "error": exc.to_dict()}

    papers = catalog.get("papers", [])
    if paper_id is not None:
        target = str(paper_id).strip().lower()
        for entry in papers:
            if str(entry.get("paper_id", "")).lower() == target:
                return {"ok": True, "data": [_project(entry)], "error": None}
        return {
            "ok": False,
            "data": None,
            "error": {"code": E_UNKNOWN_PAPER, "message": f"未知论文标识：{paper_id}"},
        }

    return {"ok": True, "data": [_project(e) for e in papers], "error": None}


def get_paper_entry(
    paper_id: str, catalog_path: str | Path | None = None
) -> dict | None:
    """工具函数：按 paper_id 返回原始目录条目（供索引/显示名使用）。"""
    try:
        catalog = _read_catalog(Path(catalog_path) if catalog_path else None)
    except AppError:
        return None
    for entry in catalog.get("papers", []):
        if str(entry.get("paper_id", "")).lower() == str(paper_id).lower():
            return entry
    return None
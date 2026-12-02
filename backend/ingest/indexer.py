"""全量索引构建与加载（幂等、原子写）。

设计要点（design 2.2.2(4) / 2.3.1）：
- 遍历 catalog 与 PDF，从空集合整体重建 index.json（幂等覆盖）。
- 输出结构符合 spec 7.3：schema_version/built_at/papers/stats/chunks。
- 单篇 PDF 缺失或损坏跳过并记入报告，不中断整体；catalog 缺失抛 CatalogError。
- 写入采用临时文件 + 原子 rename。
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.config import PROJECT_ROOT
from backend.errors import CatalogError
from backend.ingest.chunker import chunk_pages
from backend.ingest.pdf_parser import parse_pdf


SCHEMA_VERSION = 1


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class IndexDocument:
    schema_version: int
    built_at: str
    papers: list[str]
    stats: dict
    chunks: list[dict]
    titles: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "built_at": self.built_at,
            "papers": self.papers,
            "stats": self.stats,
            "chunks": self.chunks,
            "titles": self.titles,
        }

    def chunk_map(self) -> dict[str, dict]:
        return {c["chunk_id"]: c for c in self.chunks}


@dataclass
class BuildReport:
    ok: bool
    built_at: str
    papers: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    failed: list[dict] = field(default_factory=list)
    error: str | None = None


def _resolve_pdf(pdf_path: str, pdf_dir: Path) -> Path:
    p = Path(pdf_path)
    if p.is_absolute():
        return p
    candidate = PROJECT_ROOT / p
    if candidate.exists():
        return candidate
    return Path(pdf_dir) / p.name


def load_catalog(catalog_path: str | Path) -> dict:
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


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def build_index(
    catalog_path: str | Path,
    pdf_dir: str | Path,
    out_path: str | Path,
) -> BuildReport:
    """全量构建索引并写盘。"""
    built_at = _now_iso()
    catalog = load_catalog(catalog_path)
    pdf_dir = Path(pdf_dir)

    papers: list[str] = []
    failed: list[dict] = []
    chunks_all: list[dict] = []
    titles: dict[str, str] = {}
    page_count = 0

    for entry in catalog.get("papers", []):
        paper_id = str(entry.get("paper_id", "")).strip()
        if not paper_id:
            failed.append({"paper_id": "", "reason": "paper_id 缺失"})
            continue
        pdf_path = _resolve_pdf(str(entry.get("pdf_path", "")), pdf_dir)
        if not pdf_path.exists():
            failed.append({"paper_id": paper_id, "reason": f"PDF 缺失：{pdf_path.name}"})
            continue

        parsed = parse_pdf(pdf_path)
        if not parsed.ok:
            msg = parsed.error.message if parsed.error else "无法提取文本"
            failed.append({"paper_id": paper_id, "reason": msg})
            continue

        chunks = chunk_pages(paper_id, parsed.pages)
        if not chunks:
            failed.append({"paper_id": paper_id, "reason": "未产出任何 chunk"})
            continue

        papers.append(paper_id)
        titles[paper_id] = str(entry.get("title", paper_id))
        page_count += len(parsed.pages)
        chunks_all.extend(c.to_dict() for c in chunks)

    stats = {
        "paper_count": len(papers),
        "page_count": page_count,
        "chunk_count": len(chunks_all),
    }
    doc = IndexDocument(
        schema_version=SCHEMA_VERSION,
        built_at=built_at,
        papers=papers,
        stats=stats,
        chunks=chunks_all,
        titles=titles,
    )
    _atomic_write_json(Path(out_path), doc.to_dict())

    return BuildReport(
        ok=bool(papers),
        built_at=built_at,
        papers=papers,
        stats=stats,
        failed=failed,
    )


def empty_index() -> IndexDocument:
    return IndexDocument(
        schema_version=SCHEMA_VERSION,
        built_at=_now_iso(),
        papers=[],
        stats={"paper_count": 0, "page_count": 0, "chunk_count": 0},
        chunks=[],
        titles={},
    )


def load_index(path: str | Path) -> IndexDocument:
    """读取索引；缺失或 schema 不匹配时返回空索引（语义：需重建）。"""
    p = Path(path)
    if not p.exists():
        return empty_index()
    try:
        with p.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        return empty_index()
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        return empty_index()
    return IndexDocument(
        schema_version=int(data.get("schema_version", SCHEMA_VERSION)),
        built_at=str(data.get("built_at", "")),
        papers=list(data.get("papers", [])),
        stats=dict(data.get("stats", {})),
        chunks=list(data.get("chunks", [])),
        titles=dict(data.get("titles", {})),
    )
"""PDF 按页解析与清洗（pypdf）。

设计要点（design 2.1.3.6 / 2.3.1）：
- 按物理页提取文本，page 为真实物理页号（1 起），保证引用可回溯。
- 空文本页跳过并计入 skipped_pages。
- 清洗：行尾连字符拼接、连续空白归一、跨页重复页眉/页脚剔除。
- 文件损坏/无文本层返回 ok=false 与 error.code=E_PARSE_FAILED，不抛异常。
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from backend.errors import AppError, E_PARSE_FAILED


@dataclass
class PageText:
    page: int
    text: str


@dataclass
class ParseResult:
    ok: bool
    pages: list[PageText] = field(default_factory=list)
    skipped_pages: int = 0
    page_count: int = 0
    error: AppError | None = None


_WS_RE = re.compile(r"[ \t\u00a0]+")


def _normalize_lines(raw: str) -> list[str]:
    """将原始文本拆行并归一每行内空白；保留行结构以便 section 识别。"""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"-\s*\n\s*", "", text)
    lines: list[str] = []
    for ln in text.split("\n"):
        ln = _WS_RE.sub(" ", ln).strip()
        lines.append(ln)
    return lines


def _detect_repeated_lines(per_page_lines: list[list[str]]) -> set[str]:
    """跨页重复出现的短行判定为页眉/页脚。"""
    counter: Counter[str] = Counter()
    for lines in per_page_lines:
        for ln in set(lines):
            if ln:
                counter[ln] += 1
    return {ln for ln, cnt in counter.items() if cnt >= 3 and len(ln) <= 100}


def _clean_page(lines: list[str], headers: set[str]) -> str:
    """过滤页眉页脚后压缩连续空行，返回页文本。"""
    out: list[str] = []
    blank = True
    for ln in lines:
        if ln in headers:
            continue
        if ln == "":
            if not blank and out:
                out.append("")
            blank = True
        else:
            out.append(ln)
            blank = False
    return "\n".join(out).strip()


def parse_pdf(pdf_path: str | Path) -> ParseResult:
    """按页解析 PDF；失败时返回结构化错误，不抛异常。"""
    path = Path(pdf_path)
    if not path.exists():
        return ParseResult(
            ok=False, error=AppError(E_PARSE_FAILED, f"PDF 文件不存在：{path}")
        )
    try:
        from pypdf import PdfReader
    except ImportError:
        return ParseResult(
            ok=False, error=AppError(E_PARSE_FAILED, "未安装 pypdf，无法解析 PDF")
        )

    try:
        reader = PdfReader(str(path))
        raw_pages: list[tuple[int, str]] = []
        for index, page in enumerate(reader.pages, start=1):
            try:
                raw_text = page.extract_text() or ""
            except Exception:  # 单页解析失败视为空页
                raw_text = ""
            raw_pages.append((index, raw_text))
    except Exception as exc:  # 加密/损坏等
        return ParseResult(ok=False, error=AppError(E_PARSE_FAILED, f"PDF 无法解析：{exc}"))

    if not raw_pages:
        return ParseResult(ok=False, error=AppError(E_PARSE_FAILED, "PDF 无可读页"))

    per_page_lines = [_normalize_lines(raw) for _, raw in raw_pages]
    headers = _detect_repeated_lines(per_page_lines)

    pages: list[PageText] = []
    skipped = 0
    for (page_no, _raw), lines in zip(raw_pages, per_page_lines):
        text = _clean_page(lines, headers)
        if not text:
            skipped += 1
            continue
        pages.append(PageText(page=page_no, text=text))

    if not pages:
        return ParseResult(
            ok=False,
            skipped_pages=skipped,
            page_count=len(raw_pages),
            error=AppError(E_PARSE_FAILED, "未提取到文本层（可能是扫描件）"),
        )

    return ParseResult(
        ok=True,
        pages=pages,
        skipped_pages=skipped,
        page_count=len(raw_pages),
    )
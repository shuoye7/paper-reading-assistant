"""文本切分与 section 识别。

设计要点（design 2.2.2(3) / 2.3.1）：
- chunk_id 格式 {paper_id}:p{page}:c{index}，页内 index 从 0 递增，全库唯一。
- 单 chunk len(text) ≤ 2000；默认 max_chars=1800，overlap=150。
- section 字段必存（可为空串）；识别行首编号标题或全大写短行。
- 切分边界按 段落 > 句子 > 字符。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.ingest.pdf_parser import PageText


MAX_TEXT_LEN = 2000

_NUM_HEADING_RE = re.compile(r"^\d+(\.\d+)*\s+[A-Z]")
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?。！？])\s+")


@dataclass
class Chunk:
    chunk_id: str
    paper_id: str
    page: int
    section: str
    text: str

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "paper_id": self.paper_id,
            "page": self.page,
            "section": self.section,
            "text": self.text,
        }


def _is_heading(line: str) -> bool:
    if not line or len(line) > 80:
        return False
    if _NUM_HEADING_RE.match(line):
        return True
    letters = [c for c in line if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters)


def _split_sentences(text: str) -> list[str]:
    return [s for s in _SENT_SPLIT_RE.split(text) if s]


def _split_long(text: str, max_chars: int) -> list[str]:
    """将过长文本按句子、再按字符切分到 <= max_chars。"""
    if len(text) <= max_chars:
        return [text]
    result: list[str] = []
    current = ""
    for sent in _split_sentences(text):
        if len(sent) > max_chars:
            if current:
                result.append(current)
                current = ""
            for i in range(0, len(sent), max_chars):
                result.append(sent[i : i + max_chars])
            continue
        if current and len(current) + 1 + len(sent) > max_chars:
            result.append(current)
            current = sent
        else:
            current = (current + " " + sent).strip() if current else sent
    if current:
        result.append(current)
    return result


def _units_from_text(text: str, start_section: str) -> tuple[list[tuple[str, str]], str]:
    """把页文本拆为 (section, 文本段) 单元，并返回本页最后的 section。"""
    current = start_section
    buf: list[str] = []
    units: list[tuple[str, str]] = []

    def flush() -> None:
        nonlocal buf
        if buf:
            units.append((current, " ".join(buf)))
            buf = []

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if _is_heading(line):
            flush()
            current = line
            units.append((current, line))
            continue
        buf.append(line)
    flush()
    return units, current


def _page_of(item) -> tuple[int, str]:
    if isinstance(item, PageText):
        return item.page, item.text
    return int(item["page"]), str(item["text"])


def chunk_pages(
    paper_id: str,
    pages: list,
    max_chars: int = 1800,
    overlap: int = 150,
) -> list[Chunk]:
    """将页文本切分为 Chunk 列表。"""
    if not paper_id:
        raise ValueError("paper_id 不能为空")
    max_chars = max(100, min(int(max_chars), MAX_TEXT_LEN))
    overlap = max(0, min(int(overlap), max_chars // 2))

    chunks: list[Chunk] = []
    carry_section = ""

    for page_item in pages:
        page_no, text = _page_of(page_item)
        units, carry_section = _units_from_text(text, carry_section)

        page_index = 0
        buffer = ""
        buffer_section = carry_section

        def emit(buf: str, sec: str) -> None:
            nonlocal page_index
            buf = buf.strip()
            if not buf:
                return
            chunk_id = f"{paper_id}:p{page_no}:c{page_index}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    paper_id=paper_id,
                    page=page_no,
                    section=sec,
                    text=buf[:MAX_TEXT_LEN],
                )
            )
            page_index += 1

        for sec, unit_text in units:
            for piece in _split_long(unit_text, max_chars):
                piece = piece.strip()
                if not piece:
                    continue
                if buffer and len(buffer) + 1 + len(piece) > max_chars:
                    emit(buffer, buffer_section)
                    tail = buffer[-overlap:] if overlap else ""
                    buffer = (tail + " " + piece).strip() if tail else piece
                    buffer_section = sec
                else:
                    if not buffer:
                        buffer_section = sec
                    buffer = (buffer + "\n" + piece).strip() if buffer else piece

        if buffer:
            emit(buffer, buffer_section)

    return chunks
"""offline / mock 模板生成（spec 4.2 / 14.1 / design 2.3.7 / 3.3）。

摘句统一复用共享 dimension 模块：还原连字、去除句首截断残句、合并空白，
绝不直接取首句造成 "ectors." 之类的碎片。
"""

from __future__ import annotations

from backend.retrieval.dimension import (
    MISSING_TEXT,
    PLACEHOLDER,
    is_truncated_head,
    normalize_text,
    split_sentences,
)


def first_sentence(text: str, max_len: int = 300) -> str:
    """取首个非截断的完整句并截断到 max_len。"""
    normalized = normalize_text(text)
    for sentence in split_sentences(normalized):
        if is_truncated_head(sentence):
            continue
        if len(sentence) <= max_len:
            return sentence
        idx = sentence.rfind(" ", 0, max_len)
        return (sentence[:idx] if idx > 40 else sentence[:max_len]).rstrip()
    return ""


def offline_qa_answer(evidence: list[dict]) -> str:
    """offline 问答：把证据句按出处模板拼接。"""
    lines = []
    for item in evidence:
        paper_name = item.get("paper_name", item.get("paper_id", "论文"))
        page = item.get("page", "?")
        sentence = item.get("sentence", "")
        chunk_id = item.get("chunk_id", "")
        lines.append(f"根据《{paper_name}》第 {page} 页：{sentence} [{chunk_id}]")
    return "\n".join(lines)


def offline_card_field(field: str, evidence_text: str) -> str:
    """offline 速读卡单字段：取完整句，无内容用占位。"""
    sentence = first_sentence(evidence_text, max_len=300)
    return sentence or PLACEHOLDER


def offline_compare_cell(evidence_text: str) -> str:
    """offline 对比单元格：取完整句，无内容用占位。"""
    sentence = first_sentence(evidence_text, max_len=200)
    return sentence or MISSING_TEXT
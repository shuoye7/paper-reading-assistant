"""共享维度检索与完整句摘句（spec 5.2 / 5.3 / 14.1 / 14.2，design 3.2）。

供速读卡（card）与对比表（compare）复用，保证「论文 × 维度」双重一致：
- DIMENSION_TERMS：各维度针对性检索词；WEAK_TERMS 标记易误命中的弱词（如 not/only）；
- normalize_text：修复 ﬁ/ﬂ 等连字、控制符与多余空白；
- split_sentences：缩写感知断句（不把 "vs. 41.5"、"et al." 切成半句）；
- is_truncated_head：丢弃句首截断残句（"ectors."、"been used as…"）；
- is_numeric_heavy：过滤图表/表格数字噪声句；
- search_dimension / pick_dimension_evidence：按 paper_id 打分前过滤，强词优先产出可回溯证据。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


PLACEHOLDER = "未在检索片段中找到可靠依据"
MISSING_TEXT = "未找到依据"

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}

_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SENT_RE = re.compile(r"(?<=[.!?。！？])\s+")
_ENDING_ABBREV = (
    "vs.", "al.", "e.g.", "i.e.", "etc.", "fig.", "figs.", "eq.", "eqs.",
    "no.", "cf.", "dr.", "mr.", "ms.", "st.", "ref.", "sec.",
)

DIMENSION_TERMS = {
    "research_question": [
        "problem", "question", "challenge", "we address", "we study", "goal", "aim",
    ],
    "method": [
        "we propose", "propose", "model", "encoder", "retriever", "training method",
        "approach", "architecture", "method",
    ],
    "data": [
        "dataset", "training", "dev", "test", "benchmark", "corpus", "data",
    ],
    "metric": [
        "metric", "evaluation", "accuracy", "exact match", "recall", "em", "f1",
    ],
    "main_findings": [
        "results", "conclusion", "improve", "outperform", "achieve",
    ],
    "limitations": [
        "limitation", "future work", "however", "drawback", "not", "only",
    ],
}

# 弱词：命中不足以单独判定维度，仅作兜底（强词优先）
WEAK_TERMS = {
    "limitations": {"not", "only"},
}

FIELD_TO_DIMENSION = {
    "research_question": "research_question",
    "method": "method",
    "data": "data",
    "main_findings": "main_findings",
    "limitations": "limitations",
}

COMPARE_DIMENSION_TO_KEY = {
    "方法": "method",
    "数据集": "data",
    "评价指标": "metric",
    "主要结论": "main_findings",
    "局限": "limitations",
}


@dataclass
class DimensionEvidence:
    text: str
    paper_id: str
    page: int
    chunk_id: str
    snippet: str
    dimension: str
    consistent: bool = True


def normalize_text(text: str) -> str:
    """还原连字、去控制符、连续空白归一为单空格并 strip；不抛异常。"""
    if not isinstance(text, str) or not text:
        return ""
    for lig, repl in _LIGATURES.items():
        text = text.replace(lig, repl)
    text = _CTRL_RE.sub("", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """缩写感知的句子切分：避免在 "vs."、"et al."、"e.g." 等处切出半句。"""
    normalized = normalize_text(text)
    if not normalized:
        return []
    raw = _SENT_RE.split(normalized)
    merged: list[str] = []
    buf = ""
    for part in raw:
        part = part.strip()
        if not part:
            continue
        buf = (buf + " " + part).strip() if buf else part
        low = buf.lower()
        if any(low.endswith(ab) for ab in _ENDING_ABBREV):
            continue
        if re.search(r"(?:^|\s)[A-Za-z]\.$", buf):  # 单个姓名首字母 "J."
            continue
        merged.append(buf)
        buf = ""
    if buf:
        merged.append(buf)
    return merged


def is_truncated_head(sentence: str) -> bool:
    """判断句首是否为被截断的残句（如 'ectors.'、'been used as...'）。"""
    s = sentence.strip()
    if not s:
        return True
    first = s[0]
    if first.isalpha() and first.islower():
        return True
    if first in ",.;:)]}":
        return True
    return False


def is_numeric_heavy(sentence: str) -> bool:
    """过滤图表/表格数字噪声句（如从图注抽取的数字串）。"""
    if not sentence:
        return True
    digits = sum(1 for c in sentence if c.isdigit())
    letters = sum(1 for c in sentence if c.isalpha())
    if letters == 0:
        return True
    if digits / max(1, len(sentence)) > 0.18:
        return True
    if len(sentence.split()) > 8 and digits > letters * 0.5:
        return True
    return False


def _term_pattern(term: str) -> re.Pattern:
    escaped = re.escape(term)
    if " " in term or len(term) <= 3:
        return re.compile(r"\b" + escaped + r"\b")
    return re.compile(r"\b" + escaped + r"\w*")


_TERM_CACHE: dict[str, list[tuple[str, re.Pattern]]] = {}


def _terms(dimension: str) -> list[tuple[str, re.Pattern]]:
    if dimension not in _TERM_CACHE:
        _TERM_CACHE[dimension] = [
            (t, _term_pattern(t)) for t in DIMENSION_TERMS.get(dimension, [])
        ]
    return _TERM_CACHE[dimension]


def _term_score(sentence: str, dimension: str) -> tuple[int, int]:
    """返回 (强词命中数, 弱词命中数)。"""
    low = sentence.lower()
    weak = WEAK_TERMS.get(dimension, set())
    strong = 0
    weak_hits = 0
    for term, pattern in _terms(dimension):
        if pattern.search(low):
            if term in weak:
                weak_hits += 1
            else:
                strong += 1
    return strong, weak_hits


_TRAILING_WORDS = {
    "such", "and", "the", "a", "an", "of", "to", "with", "by", "in", "on", "for",
    "that", "which", "as", "or", "but", "while", "however", "than", "these", "this",
    "its", "their", "we", "our",
}


def _cut(sentence: str, max_len: int) -> str:
    """截断到 max_len 并去掉尾部悬垂连接词，避免出现 "… Such" 之类残尾。"""
    if len(sentence) <= max_len:
        return sentence
    segment = sentence[:max_len]
    idx = segment.rfind(" ")
    if idx > 40:
        segment = segment[:idx]
    words = segment.split()
    while words:
        last = words[-1]
        stripped = last.lower().strip(",;:")
        if (
            stripped in _TRAILING_WORDS
            or last.endswith("-")
            or (last.startswith("(") and ")" not in last)
            or (last.startswith("[") and "]" not in last)
        ):
            words.pop()
            continue
        break
    result = " ".join(words).rstrip(",;: ")
    return result or sentence[:max_len].rstrip()


def extract_complete_sentence(text: str, dimension: str, max_len: int = 300) -> str:
    """仅取含该维度关键词的完整句；无合格完整句返回空串（不返回半句碎片）。"""
    for sentence in split_sentences(text):
        if is_truncated_head(sentence) or is_numeric_heavy(sentence):
            continue
        strong, weak = _term_score(sentence, dimension)
        if strong + weak == 0:
            continue
        return _cut(sentence, max_len)
    return ""


def dimension_query(dimension: str) -> str:
    words: list[str] = []
    for term in DIMENSION_TERMS.get(dimension, []):
        for word in term.split():
            if word not in words:
                words.append(word)
    return " ".join(words)


def search_dimension(retriever, paper_id: str, dimension: str, top_k: int = 8) -> list:
    """按维度词表检索，打分前强制 paper_id 过滤。"""
    query = dimension_query(dimension)
    if not query:
        return []
    return retriever.search(query, paper_ids=[paper_id], top_k=top_k)


def pick_dimension_evidence(
    retriever,
    paper_id: str,
    dimension: str,
    max_len: int = 300,
    hits=None,
):
    """组合检索 + 完整句摘句 + 维度一致性，返回 DimensionEvidence 或 None。"""
    if hits is None:
        hits = search_dimension(retriever, paper_id, dimension, top_k=8)

    best_sent = None
    best_hit = None
    best_score = -1.0
    for hit in hits:
        text = getattr(hit, "text", "") or getattr(hit, "snippet", "")
        for sentence in split_sentences(text):
            if is_truncated_head(sentence) or is_numeric_heavy(sentence):
                continue
            strong, weak = _term_score(sentence, dimension)
            if strong + weak == 0:
                continue
            score = strong * 10 + weak * 2 + float(getattr(hit, "norm_score", 0.0))
            if score > best_score:
                best_score = score
                best_sent = sentence
                best_hit = hit

    if best_sent is None or best_hit is None:
        return None

    text = _cut(best_sent, max_len)
    snippet = best_sent if len(best_sent) <= 600 else _cut(best_sent, 600)
    if text not in snippet:
        snippet = best_sent

    hit_paper = getattr(best_hit, "paper_id", "")
    return DimensionEvidence(
        text=text,
        paper_id=hit_paper,
        page=int(getattr(best_hit, "page", 0)),
        chunk_id=getattr(best_hit, "chunk_id", ""),
        snippet=snippet,
        dimension=dimension,
        consistent=(hit_paper == paper_id),
    )
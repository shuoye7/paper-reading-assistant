"""本地 BM25-lite 检索。

设计要点（design 2.2.2(5) / 2.3.2）：
- 纯标准库词频相关度打分，支持 paper_ids 过滤与 Top-K。
- 查询预处理含英文停用词、轻量词干归一与"中文→英文术语映射"。
- score 降序；score<=0 不返回；norm_score=score/max_score；<0.15 视为弱命中。
- snippet 定位首个命中词前后各扩约 120 字符、硬截断 <=300。
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from backend.ingest.indexer import IndexDocument


_WORD_RE = re.compile(r"[a-z0-9]+")

_STOPWORDS = {
    "the", "a", "an", "of", "and", "or", "to", "is", "are", "was", "were", "be", "been",
    "being", "we", "our", "you", "your", "it", "its", "this", "that", "these", "those",
    "for", "in", "on", "at", "by", "with", "as", "from", "which", "who", "what", "how",
    "why", "do", "does", "did", "can", "could", "would", "should", "may", "might", "will",
    "there", "their", "they", "he", "she", "his", "her", "them", "than", "then", "so", "if",
    "not", "no", "but", "also", "such", "into", "about", "between", "up", "out", "over",
}

# 中文→英文术语映射（解决英文语料 + 中文提问的桥接）
CN_TERM_MAP = {
    "检索": ["retrieval"],
    "生成": ["generation"],
    "密集": ["dense"],
    "段落": ["passage"],
    "数据集": ["dataset", "data"],
    "数据": ["data", "dataset"],
    "局限": ["limitation", "limitations"],
    "缺点": ["limitation", "drawback"],
    "优点": ["advantage", "benefit"],
    "预训练": ["pretraining"],
    "训练": ["training"],
    "对比": ["compare", "comparison"],
    "比较": ["compare", "comparison"],
    "方法": ["method", "approach"],
    "结果": ["result", "results"],
    "结论": ["conclusion", "findings"],
    "评价": ["evaluation"],
    "指标": ["metric", "metrics"],
    "实验": ["experiment", "experimental"],
    "模型": ["model"],
    "问题": ["question", "problem"],
    "作者": ["author"],
    "年份": ["year"],
    "发表": ["publication", "venue"],
    "会议": ["conference"],
    "期刊": ["journal"],
    "文档": ["document"],
    "证据": ["evidence"],
    "性能": ["performance"],
    "架构": ["architecture"],
    "编码器": ["encoder"],
    "索引": ["index"],
}

WEAK_HIT_THRESHOLD = 0.15


@dataclass
class RetrievalHit:
    chunk_id: str
    paper_id: str
    page: int
    score: float
    snippet: str
    section: str = ""
    text: str = ""
    norm_score: float = 0.0

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "paper_id": self.paper_id,
            "page": self.page,
            "score": round(self.score, 4),
            "norm_score": round(self.norm_score, 4),
            "snippet": self.snippet,
        }


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    return word


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for word in _WORD_RE.findall(text.lower()):
        if word in _STOPWORDS:
            continue
        if len(word) < 2 and not word.isdigit():
            continue
        tokens.append(_stem(word))
    return tokens


def _query_tokens(query: str) -> list[str]:
    tokens = _tokenize(query)
    for cn, eng_terms in CN_TERM_MAP.items():
        if cn in query:
            for term in eng_terms:
                for part in term.split():
                    tokens.append(_stem(part))
    return tokens


def _make_snippet(text: str, query: str, max_len: int = 300) -> str:
    if not text:
        return ""
    lower = text.lower()
    positions = []
    for word in _WORD_RE.findall(query.lower()):
        if len(word) < 2:
            continue
        idx = lower.find(word)
        if idx >= 0:
            positions.append(idx)
    start = max(0, (min(positions) if positions else 0) - 120)
    if start > 0:
        space = text.find(" ", start)
        if space != -1 and space < start + 40:
            start = space + 1
    end = min(len(text), start + max_len)
    if end < len(text):
        space = text.rfind(" ", start, end)
        if space > start:
            end = space
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet[:max_len + 6]


class Retriever:
    """基于倒排词频的本地检索器。"""

    def __init__(self, index: IndexDocument) -> None:
        self.index = index
        self.chunks = list(index.chunks)
        self.titles = dict(getattr(index, "titles", {}) or {})
        self._prepare()

    def _prepare(self) -> None:
        self.N = len(self.chunks)
        self.df: dict[str, int] = {}
        self.avg_len = 0.0
        total_len = 0
        for chunk in self.chunks:
            tokens = _tokenize(chunk.get("text", ""))
            chunk["_tokens"] = tokens
            chunk["_tf"] = {}
            for t in tokens:
                chunk["_tf"][t] = chunk["_tf"].get(t, 0) + 1
            for t in set(tokens):
                self.df[t] = self.df.get(t, 0) + 1
            chunk["_section_tokens"] = set(_tokenize(chunk.get("section", "")))
            chunk["_len"] = len(tokens)
            total_len += len(tokens)
        self.avg_len = (total_len / self.N) if self.N else 0.0

    def _idf(self, token: str) -> float:
        df = self.df.get(token, 0)
        return math.log((self.N - df + 0.5) / (df + 0.5) + 1.0)

    def search(
        self,
        query: str,
        paper_ids: list[str] | None = None,
        top_k: int = 8,
    ) -> list[RetrievalHit]:
        if not query or not query.strip() or self.N == 0:
            return []
        q_tokens = _query_tokens(query)
        if not q_tokens:
            return []

        paper_filter = set(paper_ids) if paper_ids else None
        title_tokens = {
            pid: set(_tokenize(title)) for pid, title in self.titles.items()
        }

        k1 = 1.2
        b = 0.75
        scored: list[tuple[float, dict]] = []

        for chunk in self.chunks:
            if paper_filter is not None and chunk.get("paper_id") not in paper_filter:
                continue
            tf_map = chunk["_tf"]
            length = chunk["_len"]
            score = 0.0
            for token in q_tokens:
                tf = tf_map.get(token, 0)
                if tf <= 0:
                    continue
                idf = self._idf(token)
                denom = tf + k1 * (1 - b + b * (length / self.avg_len if self.avg_len else 0))
                tf_score = tf * (k1 + 1) / denom if denom else 0.0
                weight = 1.0
                if token in chunk["_section_tokens"]:
                    weight *= 1.2
                if token in title_tokens.get(chunk.get("paper_id"), set()):
                    weight *= 1.1
                score += idf * tf_score * weight
            if score > 0:
                scored.append((score, chunk))

        if not scored:
            return []
        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[: max(1, int(top_k))]
        max_score = top[0][0] if top else 0.0

        hits: list[RetrievalHit] = []
        for score, chunk in top:
            norm = score / max_score if max_score > 0 else 0.0
            hits.append(
                RetrievalHit(
                    chunk_id=chunk["chunk_id"],
                    paper_id=chunk["paper_id"],
                    page=int(chunk["page"]),
                    score=score,
                    snippet=_make_snippet(chunk.get("text", ""), query),
                    section=chunk.get("section", ""),
                    text=chunk.get("text", ""),
                    norm_score=norm,
                )
            )
        return hits
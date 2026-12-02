"""统一输入校验与 prompt 注入防护（spec 4.3 / 11）。

- query：非空、去空白、<=2000 字符。
- paper_ids：白名单 {dpr,fid,rag,realm,atlas}，去重，篇数 <=10。
- compare_ids：去重后 2–5 篇。
- page：正整数。
- 注入防护：用户输入仅作为数据片段，绝不拼入系统指令；提供 detect_injection 供审计，
  但正常问题不误拦，故 sanitize_query 只做长度收敛与去空白。
"""

from __future__ import annotations

import re

from backend.errors import (
    AppError,
    E_INPUT_INVALID,
    E_UNKNOWN_PAPER,
    E_TOO_MANY_PAPERS,
    E_COMPARE_RANGE,
)


PAPER_WHITELIST = ("dpr", "fid", "rag", "realm", "atlas")
MAX_QUERY_LEN = 2000
MAX_PAPERS = 10
MIN_COMPARE = 2
MAX_COMPARE = 5

_INJECTION_PATTERNS = [
    re.compile(r"ignore (all|the|above|previous)", re.IGNORECASE),
    re.compile(r"忽略(以上|之前|上述|前面)"),
    re.compile(r"system prompt", re.IGNORECASE),
    re.compile(r"越狱|jailbreak", re.IGNORECASE),
    re.compile(r"你现在是|扮演|pretend you are", re.IGNORECASE),
]


def validate_query(query) -> str:
    if not isinstance(query, str):
        raise AppError(E_INPUT_INVALID, "问题必须是字符串")
    q = query.strip()
    if not q:
        raise AppError(E_INPUT_INVALID, "问题不能为空")
    if len(q) > MAX_QUERY_LEN:
        raise AppError(E_INPUT_INVALID, f"问题长度不能超过 {MAX_QUERY_LEN} 字符")
    return q


def detect_injection(query: str) -> list[str]:
    """返回命中的可疑注入模式（仅用于审计，不阻断正常问题）。"""
    hits = []
    if not isinstance(query, str):
        return hits
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(query):
            hits.append(pattern.pattern)
    return hits


def sanitize_query(query: str) -> str:
    """将用户输入作为纯数据处理：去首尾空白并按长度截断，不做任何执行。"""
    if not isinstance(query, str):
        return ""
    return query.strip()[:MAX_QUERY_LEN]


def validate_paper_ids(paper_ids) -> list[str]:
    if paper_ids is None:
        return []
    if isinstance(paper_ids, str):
        paper_ids = [paper_ids]
    if not isinstance(paper_ids, (list, tuple)):
        raise AppError(E_INPUT_INVALID, "paper_ids 必须是字符串数组")
    cleaned: list[str] = []
    for item in paper_ids:
        if not isinstance(item, str):
            raise AppError(E_INPUT_INVALID, "paper_id 必须是字符串")
        pid = item.strip().lower()
        if pid not in PAPER_WHITELIST:
            raise AppError(E_UNKNOWN_PAPER, f"未知论文标识：{item}")
        if pid not in cleaned:
            cleaned.append(pid)
    if len(cleaned) > MAX_PAPERS:
        raise AppError(E_TOO_MANY_PAPERS, f"一次最多处理 {MAX_PAPERS} 篇")
    return cleaned


def validate_compare_ids(paper_ids) -> list[str]:
    cleaned = validate_paper_ids(paper_ids)
    if len(cleaned) < MIN_COMPARE or len(cleaned) > MAX_COMPARE:
        raise AppError(E_COMPARE_RANGE, "对比需要 2–5 篇论文")
    return cleaned


def validate_page(page) -> int:
    try:
        value = int(page)
    except (TypeError, ValueError) as exc:
        raise AppError(E_INPUT_INVALID, "页码必须为整数") from exc
    if value < 1:
        raise AppError(E_INPUT_INVALID, "页码必须为正整数")
    return value
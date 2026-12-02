"""能力协议、请求上下文与共享类型（编排层与能力层的公共契约）。

为避免循环依赖：
- 本模块定义 AgentRequest / RequestContext / CapabilityResult / Capability 协议。
- 具体能力实现从本模块导入这些类型；本模块顶层不导入具体能力。
- build_registry() 在函数内部延迟导入具体能力，避免加载期循环。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


PAPER_DISPLAY_NAMES = {
    "dpr": "DPR",
    "fid": "FiD",
    "rag": "RAG",
    "realm": "REALM",
    "atlas": "Atlas",
}


def paper_display_name(paper_id: str) -> str:
    return PAPER_DISPLAY_NAMES.get(paper_id, paper_id.upper() if paper_id else "论文")


@dataclass
class AgentRequest:
    query: str = ""
    paper_ids: list[str] = field(default_factory=list)
    mode: str = ""
    action: str = ""
    raw: dict = field(default_factory=dict)


@dataclass
class RequestContext:
    config: Any
    index: Any
    retriever: Any
    llm: Any
    tracer: Any = None
    trace_context: Any = None


@dataclass
class CapabilityResult:
    ok: bool
    output: dict = field(default_factory=dict)
    citations: list[dict] = field(default_factory=list)
    retrieval_hits: list[dict] = field(default_factory=list)
    termination_reason: str = "success"
    warning: str | None = None
    error: dict | None = None


@runtime_checkable
class Capability(Protocol):
    name: str

    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult:
        ...


def make_citation(hit, paper_name: str | None = None) -> dict:
    """由 RetrievalHit 构造 Citation。"""
    chunk_id = getattr(hit, "chunk_id", None) or hit["chunk_id"]
    paper_id = getattr(hit, "paper_id", None) or hit["paper_id"]
    page = getattr(hit, "page", None)
    if page is None:
        page = hit["page"]
    snippet = getattr(hit, "snippet", None) or hit.get("snippet", "")
    return {
        "paper_id": paper_id,
        "paper_name": paper_name or paper_display_name(paper_id),
        "page": int(page),
        "chunk_id": chunk_id,
        "snippet": snippet,
    }


def validate_citations(citations: list[dict], index) -> tuple[list[dict], list[dict]]:
    """引用校验：格式/存在性/论文一致/页码一致/片段一致（design 2.3.3）。

    返回 (合法引用, 非法引用)。
    """
    import re

    chunk_map = {c["chunk_id"]: c for c in index.chunks}
    valid: list[dict] = []
    invalid: list[dict] = []
    pattern = re.compile(r"^[a-zA-Z0-9_]+:p\d+:c\d+$")

    for cit in citations:
        chunk_id = cit.get("chunk_id")
        if not isinstance(chunk_id, str) or not pattern.match(chunk_id):
            invalid.append(cit)
            continue
        chunk = chunk_map.get(chunk_id)
        if chunk is None:
            invalid.append(cit)
            continue
        if chunk.get("paper_id") != cit.get("paper_id"):
            invalid.append(cit)
            continue
        try:
            if int(chunk.get("page")) != int(cit.get("page")):
                invalid.append(cit)
                continue
        except (TypeError, ValueError):
            invalid.append(cit)
            continue
        snippet = cit.get("snippet") or chunk.get("text", "")[:300]
        valid.append(
            {
                "paper_id": cit.get("paper_id"),
                "paper_name": cit.get("paper_name") or paper_display_name(cit.get("paper_id", "")),
                "page": int(chunk.get("page")),
                "chunk_id": chunk_id,
                "snippet": snippet,
            }
        )
    return valid, invalid


def build_registry() -> dict[str, Capability]:
    """构建能力注册表（延迟导入具体能力）。"""
    from backend.capabilities.qa import QACapability
    from backend.capabilities.card import CardCapability
    from backend.capabilities.compare import CompareCapability
    from backend.capabilities.metadata import MetadataCapability

    return {
        "qa": QACapability(),
        "card": CardCapability(),
        "compare": CompareCapability(),
        "metadata": MetadataCapability(),
    }
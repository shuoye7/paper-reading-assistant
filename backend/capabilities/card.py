"""速读卡能力（固定五字段 + 证据页码，spec 5.2 / 14.1 / design 3.3）。

五字段经共享 dimension 模块按「维度专属检索 + 完整句摘句」生成，
每个有内容字段绑定与字段一致的 evidence（page/chunk_id），
无可靠证据时统一占位「未在检索片段中找到可靠依据」。
"""

from __future__ import annotations

from backend.agent.capabilities import (
    AgentRequest,
    CapabilityResult,
    RequestContext,
    paper_display_name,
    validate_citations,
)
from backend.api.validation import validate_paper_ids
from backend.errors import AppError, E_INPUT_INVALID, E_NOT_INDEXED
from backend.retrieval.dimension import (
    FIELD_TO_DIMENSION,
    PLACEHOLDER,
    pick_dimension_evidence,
    search_dimension,
)


class CardCapability:
    name = "card"

    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult:
        paper_ids = list(request.paper_ids)
        if not paper_ids and request.raw.get("paper_id"):
            paper_ids = [request.raw.get("paper_id")]
        try:
            cleaned = validate_paper_ids(paper_ids)
        except AppError as exc:
            return CapabilityResult(
                ok=False, termination_reason=exc.termination_reason, error=exc.to_dict()
            )

        if len(cleaned) != 1:
            return CapabilityResult(
                ok=False,
                termination_reason="error",
                error={
                    "code": E_INPUT_INVALID,
                    "message": "速读卡一次只处理单篇论文，多篇请改用对比能力",
                },
            )

        paper_id = cleaned[0]
        if paper_id not in context.index.papers:
            return CapabilityResult(
                ok=False,
                termination_reason="error",
                error={"code": E_NOT_INDEXED, "message": "该论文尚未建立索引"},
            )

        card: dict = {"paper_id": paper_id}
        evidence: dict = {}
        all_citations: list[dict] = []
        all_hits: list[dict] = []

        for field, dimension in FIELD_TO_DIMENSION.items():
            hits = search_dimension(context.retriever, paper_id, dimension, top_k=8)
            all_hits.extend(h.to_dict() for h in hits)
            ev = pick_dimension_evidence(
                context.retriever, paper_id, dimension, max_len=300, hits=hits
            )
            if ev is None:
                card[field] = PLACEHOLDER
                evidence[field] = []
                continue
            card[field] = ev.text
            citation = {
                "paper_id": ev.paper_id,
                "paper_name": paper_display_name(ev.paper_id),
                "page": ev.page,
                "chunk_id": ev.chunk_id,
                "snippet": ev.snippet,
            }
            valid, _invalid = validate_citations([citation], context.index)
            evidence[field] = valid
            all_citations.extend(valid)

        card["evidence"] = evidence
        return CapabilityResult(
            ok=True,
            output=card,
            citations=all_citations,
            retrieval_hits=all_hits,
            termination_reason="success",
        )
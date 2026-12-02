"""横向对比能力（2–5 篇、逐格带来源、禁止跨篇/跨字段借用，spec 5.3 / 14.2 / design 3.4）。

复用共享 dimension 模块：每个 (维度, 论文) 单元格独立检索并强制 paper_ids=[当前论文]，
摘句为完整句；缺证据或维度/论文不一致时留空「未找到依据」，绝不跨字段/跨论文借用。
"""

from __future__ import annotations

from backend.agent.capabilities import (
    AgentRequest,
    CapabilityResult,
    RequestContext,
    paper_display_name,
    validate_citations,
)
from backend.api.validation import validate_compare_ids
from backend.errors import AppError
from backend.retrieval.dimension import (
    COMPARE_DIMENSION_TO_KEY,
    MISSING_TEXT,
    pick_dimension_evidence,
    search_dimension,
)


DIMENSIONS = ["方法", "数据集", "评价指标", "主要结论", "局限"]


class CompareCapability:
    name = "compare"

    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult:
        try:
            paper_ids = validate_compare_ids(request.paper_ids)
        except AppError as exc:
            return CapabilityResult(
                ok=False, termination_reason=exc.termination_reason, error=exc.to_dict()
            )

        cells: list[list[dict]] = []
        all_hits: list[dict] = []
        all_citations: list[dict] = []
        missing = 0
        total = len(DIMENSIONS) * len(paper_ids)

        for dimension in DIMENSIONS:
            dim_key = COMPARE_DIMENSION_TO_KEY[dimension]
            row: list[dict] = []
            for paper_id in paper_ids:
                hits = search_dimension(context.retriever, paper_id, dim_key, top_k=8)
                all_hits.extend(h.to_dict() for h in hits)
                ev = pick_dimension_evidence(
                    context.retriever, paper_id, dim_key, max_len=200, hits=hits
                )
                if ev is None or not ev.consistent or ev.paper_id != paper_id:
                    row.append(
                        {
                            "dimension": dimension,
                            "paper_id": paper_id,
                            "text": MISSING_TEXT,
                            "source": None,
                        }
                    )
                    missing += 1
                    continue

                citation = {
                    "paper_id": ev.paper_id,
                    "paper_name": paper_display_name(ev.paper_id),
                    "page": ev.page,
                    "chunk_id": ev.chunk_id,
                    "snippet": ev.snippet,
                }
                valid, _invalid = validate_citations([citation], context.index)
                source = valid[0] if valid else None
                if source is None:
                    row.append(
                        {
                            "dimension": dimension,
                            "paper_id": paper_id,
                            "text": MISSING_TEXT,
                            "source": None,
                        }
                    )
                    missing += 1
                    continue
                all_citations.append(source)
                row.append(
                    {
                        "dimension": dimension,
                        "paper_id": paper_id,
                        "text": ev.text,
                        "source": source,
                    }
                )
            cells.append(row)

        warning = f"{missing}/{total} 个单元格未找到依据" if missing else None
        output = {"papers": paper_ids, "dimensions": DIMENSIONS, "cells": cells}
        return CapabilityResult(
            ok=True,
            output=output,
            citations=all_citations,
            retrieval_hits=all_hits,
            termination_reason="success",
            warning=warning,
        )
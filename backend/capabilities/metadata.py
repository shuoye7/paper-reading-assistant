"""元数据能力：包装独立元数据工具，供编排层调用（spec 5.4）。"""

from __future__ import annotations

from backend.agent.capabilities import (
    CapabilityResult,
    RequestContext,
    AgentRequest,
)
from backend.errors import E_UNKNOWN_PAPER
from backend.tools.metadata_tool import query_paper_metadata
from backend.api.validation import PAPER_WHITELIST


class MetadataCapability:
    name = "metadata"

    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult:
        paper_id = None
        if request.paper_ids:
            paper_id = request.paper_ids[0]
        elif request.raw.get("paper_id"):
            paper_id = request.raw.get("paper_id")

        if paper_id is not None:
            pid = str(paper_id).strip().lower()
            if pid not in PAPER_WHITELIST:
                return CapabilityResult(
                    ok=False,
                    output={},
                    termination_reason="error",
                    error={"code": E_UNKNOWN_PAPER, "message": f"未知论文标识：{paper_id}"},
                )
            paper_id = pid

        result = query_paper_metadata(paper_id, catalog_path=context.config.paths.catalog)
        if not result.get("ok"):
            err = result.get("error") or {}
            return CapabilityResult(
                ok=False,
                output={},
                termination_reason="error",
                error=err,
            )

        items = result.get("data") or []
        return CapabilityResult(
            ok=True,
            output={"items": items, "count": len(items)},
            termination_reason="success",
        )
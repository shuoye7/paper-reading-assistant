"""概念问答能力（带出处、先检索后回答，spec 5.1 / design 2.1.3.3 / 2.3.3）。

- 第一步必须检索；命中为空返回 E_NO_EVIDENCE。
- 证据句打分 0.6×query 词覆盖率 + 0.4×归一化 chunk 得分，取 Top-3。
- offline 套模板"根据《X》第 P 页：…"并附 chunk_id。
- 引用经统一校验，合法引用为 0 时标注无依据、不伪造；只摘录不改写。
"""

from __future__ import annotations

import json
import re

from backend.agent.capabilities import (
    AgentRequest,
    CapabilityResult,
    RequestContext,
    paper_display_name,
    validate_citations,
)
from backend.api.validation import validate_paper_ids, validate_query
from backend.errors import AppError, E_NO_EVIDENCE
from backend.llm.mock import offline_qa_answer
from backend.retrieval.retriever import _query_tokens, _tokenize


_SENT_SPLIT = re.compile(r"(?<=[.!?。！？])\s+")


class QACapability:
    name = "qa"

    def _select_evidence(self, query: str, hits: list, top_n: int = 3) -> list[dict]:
        q_tokens = set(_query_tokens(query))
        candidates: list[tuple[float, object, str]] = []
        for hit in hits:
            text = getattr(hit, "text", "") or getattr(hit, "snippet", "")
            norm = getattr(hit, "norm_score", 0.0)
            for sent in _SENT_SPLIT.split(text):
                sent = sent.strip()
                if len(sent) < 8:
                    continue
                s_tokens = set(_tokenize(sent))
                coverage = (len(q_tokens & s_tokens) / len(q_tokens)) if q_tokens else 0.0
                score = 0.6 * coverage + 0.4 * norm
                candidates.append((score, hit, sent))
        candidates.sort(key=lambda item: item[0], reverse=True)

        evidence: list[dict] = []
        for _score, hit, sent in candidates:
            evidence.append(
                {
                    "paper_id": hit.paper_id,
                    "paper_name": paper_display_name(hit.paper_id),
                    "page": hit.page,
                    "chunk_id": hit.chunk_id,
                    "sentence": sent[:300],
                }
            )
            if len(evidence) >= top_n:
                break
        return evidence

    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult:
        try:
            query = validate_query(request.query)
            paper_ids = validate_paper_ids(request.paper_ids) or None
        except AppError as exc:
            return CapabilityResult(
                ok=False, termination_reason=exc.termination_reason, error=exc.to_dict()
            )

        hits = context.retriever.search(query, paper_ids=paper_ids, top_k=8)
        hit_dicts = [h.to_dict() for h in hits]
        if not hits:
            return CapabilityResult(
                ok=False,
                termination_reason="no_evidence",
                retrieval_hits=hit_dicts,
                error={"code": E_NO_EVIDENCE, "message": "未找到可回溯依据"},
            )

        evidence = self._select_evidence(query, hits, top_n=3)
        citations = [
            {
                "paper_id": ev["paper_id"],
                "paper_name": ev["paper_name"],
                "page": ev["page"],
                "chunk_id": ev["chunk_id"],
                "snippet": ev["sentence"],
            }
            for ev in evidence
        ]
        valid, _invalid = validate_citations(citations, context.index)
        if not valid:
            return CapabilityResult(
                ok=False,
                termination_reason="no_evidence",
                retrieval_hits=hit_dicts,
                warning="invalid_citations_from_llm",
                error={"code": E_NO_EVIDENCE, "message": "未找到明确依据"},
            )

        answer = offline_qa_answer(evidence)
        warning = None

        llm_result = None
        try:
            llm_result = context.llm.generate("qa", query, hits, "qa")
        except Exception as exc:  # 生成层异常不阻断主流程
            warning = f"llm_error:{exc}"
        if llm_result is not None and llm_result.ok:
            text = llm_result.text
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict) and parsed.get("text"):
                    text = str(parsed["text"])
            except (json.JSONDecodeError, TypeError):
                pass
            answer = text
        elif llm_result is not None:
            warning = llm_result.warning

        return CapabilityResult(
            ok=True,
            output={"answer": answer, "citations": valid},
            citations=valid,
            retrieval_hits=hit_dicts,
            termination_reason="success",
            warning=warning,
        )
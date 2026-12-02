"""API 处理器：统一信封、状态码映射、请求装配（spec 7.4 / design 2.2.2.1）。

所有业务端点最终都经编排层 Orchestrator.handle 执行，保证统一留痕与信封结构。
返回 (http_status, envelope)。
"""

from __future__ import annotations

import uuid

from backend.agent.capabilities import AgentRequest
from backend.errors import (
    E_INPUT_INVALID,
    E_UNKNOWN_PAPER,
    E_NOT_INDEXED,
    E_NO_EVIDENCE,
    E_COMPARE_RANGE,
    E_TOO_MANY_PAPERS,
    E_UNSUPPORTED,
    E_CATALOG_ERROR,
    E_INTERNAL,
    E_PARSE_FAILED,
)
from backend.tools.metadata_tool import query_paper_metadata


ERROR_HTTP_STATUS = {
    E_INPUT_INVALID: 400,
    E_UNKNOWN_PAPER: 400,
    E_COMPARE_RANGE: 400,
    E_TOO_MANY_PAPERS: 400,
    E_NOT_INDEXED: 409,
    E_NO_EVIDENCE: 200,
    E_UNSUPPORTED: 200,
    E_CATALOG_ERROR: 500,
    E_INTERNAL: 500,
    E_PARSE_FAILED: 500,
}


def status_for(envelope: dict) -> int:
    if envelope.get("ok"):
        return 200
    code = (envelope.get("error") or {}).get("code")
    return ERROR_HTTP_STATUS.get(code, 500)


def _bad_request(message: str) -> dict:
    return {
        "ok": False,
        "data": None,
        "error": {"code": E_INPUT_INVALID, "message": message},
        "trace_id": uuid.uuid4().hex,
    }


def _ok(data, trace_id: str | None = None) -> dict:
    return {
        "ok": True,
        "data": data,
        "error": None,
        "trace_id": trace_id or uuid.uuid4().hex,
    }


def handle_health(state) -> tuple[int, dict]:
    from pathlib import Path

    index = state.index
    page_keys = set()
    for chunk in index.chunks:
        page_keys.add((chunk.get("paper_id"), chunk.get("page")))
    page_count = len(page_keys)

    trace_count = 0
    try:
        trace_dir = Path(state.config.paths.traces_dir)
        trace_count = len(list(trace_dir.glob("*_trace.json")))
    except OSError:
        trace_count = 0

    data = {
        "status": "ok",
        "index_loaded": bool(index.chunks),
        "paper_count": len(index.papers),
        "page_count": page_count,
        "chunk_count": len(index.chunks),
        "trace_count": trace_count,
        "skills_count": 2,
        "mcp_tool": "query_paper_metadata",
        "mode": state.config.mode,
    }
    return 200, _ok(data)


def handle_papers(state) -> tuple[int, dict]:
    index = state.index
    chunk_counts: dict[str, int] = {}
    page_sets: dict[str, set] = {}
    for chunk in index.chunks:
        pid = chunk.get("paper_id")
        chunk_counts[pid] = chunk_counts.get(pid, 0) + 1
        page_sets.setdefault(pid, set()).add(chunk.get("page"))

    meta_result = query_paper_metadata(catalog_path=state.config.paths.catalog)
    meta_items = meta_result.get("data") or []
    data = []
    for item in meta_items:
        pid = item.get("paper_id")
        data.append(
            {
                "paper_id": pid,
                "title": item.get("title", pid),
                "year": item.get("year"),
                "page_count": len(page_sets.get(pid, set())),
                "chunk_count": chunk_counts.get(pid, 0),
                "indexed": pid in index.papers,
            }
        )
    return 200, _ok(data)


def _run(state, request: AgentRequest) -> tuple[int, dict]:
    envelope = state.orchestrator.handle(request)
    return status_for(envelope), envelope


def handle_agent(state, body: dict) -> tuple[int, dict]:
    query = body.get("query", "")
    paper_ids = body.get("paper_ids") or []
    if isinstance(paper_ids, str):
        paper_ids = [paper_ids]
    request = AgentRequest(
        query=query if isinstance(query, str) else "",
        paper_ids=paper_ids if isinstance(paper_ids, list) else [],
        mode=str(body.get("mode", "") or ""),
        action=str(body.get("action", "") or ""),
        raw=body,
    )
    return _run(state, request)


def handle_qa(state, body: dict) -> tuple[int, dict]:
    query = body.get("query", "")
    paper_ids = body.get("paper_ids") or []
    if isinstance(paper_ids, str):
        paper_ids = [paper_ids]
    request = AgentRequest(
        query=query if isinstance(query, str) else "",
        paper_ids=paper_ids if isinstance(paper_ids, list) else [],
        action="qa",
        raw=body,
    )
    return _run(state, request)


def handle_card(state, body: dict) -> tuple[int, dict]:
    paper_id = body.get("paper_id")
    paper_ids = [paper_id] if paper_id else []
    request = AgentRequest(
        query=str(body.get("query", "") or ""),
        paper_ids=paper_ids,
        action="card",
        raw=body,
    )
    return _run(state, request)


def handle_compare(state, body: dict) -> tuple[int, dict]:
    paper_ids = body.get("paper_ids") or []
    if isinstance(paper_ids, str):
        paper_ids = [paper_ids]
    request = AgentRequest(
        query=str(body.get("query", "") or ""),
        paper_ids=paper_ids if isinstance(paper_ids, list) else [],
        action="compare",
        raw=body,
    )
    return _run(state, request)


def handle_metadata(state, params: dict) -> tuple[int, dict]:
    paper_id = None
    values = params.get("paper_id")
    if values:
        paper_id = values[0] if isinstance(values, list) else values
    paper_ids = [paper_id] if paper_id else []
    request = AgentRequest(
        query="元数据查询",
        paper_ids=paper_ids,
        action="metadata",
        raw={"paper_id": paper_id},
    )
    return _run(state, request)
"""生成三条可复现真实 trace（问答 / 速读卡 / 对比），spec 10 / T20 / T35。

- 使用真实索引（data/index/index.json，5 篇 / 83 页 / 243 chunks）。
- 若索引缺失或为空，先运行 build_index 尝试构建；仍为空则报错退出，
  绝不用演示/mock 数据覆盖真实索引。
- 生成前清理目标文件；结束校验每条 citation 的 chunk_id 均可在索引中回溯。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.agent.capabilities import AgentRequest  # noqa: E402
from backend.agent.orchestrator import Orchestrator  # noqa: E402
from backend.config import ensure_runtime_dirs, load_config  # noqa: E402
from backend.ingest.indexer import build_index, load_index  # noqa: E402
from backend.llm.client import LLMClient  # noqa: E402
from backend.retrieval.retriever import Retriever  # noqa: E402
from backend.trace.tracer import Tracer  # noqa: E402


def _load_real_index(config):
    index = load_index(config.paths.index)
    if index.chunks:
        return index
    report = build_index(config.paths.catalog, config.paths.pdf_dir, config.paths.index)
    index = load_index(config.paths.index)
    if index.chunks:
        print(f"[traces] 已构建真实索引：{len(index.papers)} 篇 / {index.stats.get('page_count')} 页 / {len(index.chunks)} chunks")
        return index
    print("[traces][error] 未检测到真实索引，且自动构建失败；请先放置 PDF 并运行 scripts/build_index.py")
    for item in report.failed:
        print(f"[traces][skip] {item.get('paper_id')}: {item.get('reason')}")
    return None


def main() -> int:
    config = load_config()
    ensure_runtime_dirs(config)

    index = _load_real_index(config)
    if index is None or not index.chunks:
        return 1
    print(f"[traces] 使用真实索引：{len(index.papers)} 篇 / {index.stats.get('page_count')} 页 / {len(index.chunks)} chunks")

    retriever = Retriever(index)
    llm = LLMClient(config)
    tracer = Tracer(config)
    orchestrator = Orchestrator(config, index, retriever, llm, tracer)

    for name in ("qa_trace.json", "card_trace.json", "compare_trace.json"):
        target = Path(config.paths.traces_dir) / name
        if target.exists():
            target.unlink()

    requests = [
        ("qa", AgentRequest(query="What dataset does DPR use for training?", paper_ids=["dpr"], action="qa")),
        ("card", AgentRequest(paper_ids=["dpr"], action="card")),
        ("compare", AgentRequest(paper_ids=["dpr", "fid", "rag"], action="compare")),
    ]

    chunk_map = {c["chunk_id"]: c for c in index.chunks}
    ok_all = True
    for name, request in requests:
        envelope = orchestrator.handle(request)
        status = "ok" if envelope.get("ok") else (envelope.get("error") or {}).get("code")
        print(f"[traces] {name}: ok={envelope.get('ok')} status={status} trace_id={envelope.get('trace_id')}")

        trace_path = Path(config.paths.traces_dir) / f"{name}_trace.json"
        if not trace_path.exists():
            print(f"[traces][error] 未生成 {trace_path}")
            ok_all = False
            continue
        with trace_path.open("r", encoding="utf-8") as fh:
            record = json.load(fh)
        citations = record.get("citations") or []
        bad = [c.get("chunk_id") for c in citations if c.get("chunk_id") not in chunk_map]
        if bad:
            print(f"[traces][error] {name} 存在无法回溯的引用：{bad}")
            ok_all = False
        else:
            print(f"[traces] {name}: {len(citations)} 条引用全部可回溯")

    print("[traces] done." if ok_all else "[traces] 完成但有校验失败项")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
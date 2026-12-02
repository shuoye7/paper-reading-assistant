"""测试公共夹具：内存索引、配置、请求与假 LLM。

测试不依赖用户下载的真实 PDF：使用内置论文片段文本构造索引。
"""

from __future__ import annotations

import sys
import tempfile
from dataclasses import replace
from pathlib import Path

# 确保项目根可导入（当从 tests 目录直接运行时）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.agent.capabilities import AgentRequest, RequestContext  # noqa: E402
from backend.config import (  # noqa: E402
    AppConfig,
    LlmConfig,
    PathConfig,
    PROJECT_ROOT as CFG_ROOT,
    TimeoutConfig,
)
from backend.ingest.indexer import IndexDocument  # noqa: E402
from backend.llm.client import LLMResult  # noqa: E402
from backend.retrieval.retriever import Retriever  # noqa: E402


PAPER_TEXTS = {
    "dpr": (
        "Dense Passage Retrieval for open-domain question answering. "
        "Our research question addresses how to build dense retrieval. "
        "We propose a dual-encoder method and model architecture. "
        "The dataset is Natural Questions TriviaQA WebQuestions CuratedTREC. "
        "Evaluation metrics include exact match and recall. "
        "Results show we outperform BM25 on all benchmarks. "
        "However a limitation is the need for labelled pairs and future work is scaling."
    ),
    "fid": (
        "FiD leverages passage retrieval with generative models for open domain question answering. "
        "The research question addresses how to combine retrieved passages. "
        "We propose a fusion-in-decoder method and architecture. "
        "The dataset is Natural Questions and TriviaQA. "
        "Evaluation metrics include exact match. "
        "Results show strong performance and improve over baselines. "
        "However a limitation is computational cost and future work explores efficiency."
    ),
    "rag": (
        "Retrieval-Augmented Generation for knowledge-intensive NLP tasks. "
        "Our research question addresses knowledge-intensive generation. "
        "We propose a retriever generator method and architecture. "
        "The dataset includes TriviaQA and WebQuestions. "
        "Evaluation metrics include exact match and F1. "
        "Results outperform baselines on several tasks. "
        "However a limitation is expensive index building and future work."
    ),
    "realm": (
        "REALM retrieval augmented language model pre-training. "
        "Our research question addresses retrieval during pre-training. "
        "We propose a retrieval method and model architecture for pretraining. "
        "The dataset includes open corpus text. "
        "Evaluation metrics include accuracy. "
        "Results improve performance on question answering. "
        "However a limitation is training cost and future work."
    ),
    "atlas": (
        "Atlas few-shot learning with retrieval augmented language models. "
        "Our research question addresses few-shot knowledge tasks. "
        "We propose a retrieval augmented method and model architecture. "
        "The dataset includes Natural Questions. "
        "Evaluation metrics include exact match. "
        "Results show strong few-shot performance. "
        "However a limitation is retrieval overhead and future work."
    ),
}

TITLES = {
    "dpr": "Dense Passage Retrieval for Open-Domain Question Answering",
    "fid": "Leveraging Passage Retrieval with Generative Models",
    "rag": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
    "realm": "REALM: Retrieval-Augmented Language Model Pre-Training",
    "atlas": "Atlas: Few-shot Learning with Retrieval Augmented Language Models",
}


def make_index() -> IndexDocument:
    chunks = []
    for pid, text in PAPER_TEXTS.items():
        chunks.append(
            {
                "chunk_id": f"{pid}:p1:c0",
                "paper_id": pid,
                "page": 1,
                "section": "1 Introduction",
                "text": text,
            }
        )
        chunks.append(
            {
                "chunk_id": f"{pid}:p2:c0",
                "paper_id": pid,
                "page": 2,
                "section": "3 Method",
                "text": f"Additional details about the {pid} method, dataset and results.",
            }
        )
    return IndexDocument(
        schema_version=1,
        built_at="2026-12-02T00:00:00Z",
        papers=list(PAPER_TEXTS.keys()),
        stats={"paper_count": len(PAPER_TEXTS), "page_count": len(PAPER_TEXTS) * 2, "chunk_count": len(chunks)},
        chunks=chunks,
        titles=dict(TITLES),
    )


class FakeLLM:
    """默认 offline 的假 LLM；可配置为返回成功文本或抛错。"""

    def __init__(self, online: bool = False, behavior: str = "offline") -> None:
        self.online = online
        self.behavior = behavior

    def is_online(self) -> bool:
        return self.online

    def generate(self, task, query, fragments, output_schema="text") -> LLMResult:
        if self.behavior == "offline":
            return LLMResult(ok=False, mode="offline", warning="offline_mode")
        if self.behavior == "ok":
            return LLMResult(ok=True, mode="online", text="online answer")
        if self.behavior == "raise":
            raise RuntimeError("mock llm failure")
        return LLMResult(ok=False, mode="degraded", warning="degraded_to_offline", error="timeout")


def make_config(tmpdir, catalog=None) -> AppConfig:
    base = Path(tmpdir)
    catalog_path = Path(catalog) if catalog else (CFG_ROOT / "papers" / "catalog.json")
    paths = PathConfig(
        project_root=base,
        catalog=catalog_path,
        pdf_dir=base / "papers" / "pdf",
        index=base / "data" / "index" / "index.json",
        traces_dir=base / "traces",
        traces_runs=base / "traces" / "runs",
        frontend_dir=base / "frontend",
    )
    return AppConfig(
        mode="offline",
        llm=LlmConfig(),
        paths=paths,
        timeouts=TimeoutConfig(),
    )


def make_context(index=None, llm=None, tmpdir=None):
    idx = index or make_index()
    cfg = make_config(tmpdir or tempfile.mkdtemp())
    return RequestContext(
        config=cfg,
        index=idx,
        retriever=Retriever(idx),
        llm=llm or FakeLLM(),
    )


def make_request(**kwargs) -> AgentRequest:
    return AgentRequest(**kwargs)
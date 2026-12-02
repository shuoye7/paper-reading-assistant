"""trace 记录器（spec 10 / design 2.1.3.8 / 2.3.8）。

每个请求采集并落盘一条 12 字段结构化 trace：
trace_id,timestamp,input,intent,capability,skill,retrieval_hits,citations,output,
termination_reason,duration_ms,error。

写入策略：
- traces/runs/{trace_id}.json：每请求完整 trace；
- traces/{qa|card|compare}_trace.json：按能力覆盖（保留同类最近一次）；
- metadata/unsupported 只写 runs。
所有落盘前做密钥脱敏；写盘失败仅记日志，不影响主响应。
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.agent.capabilities import AgentRequest, CapabilityResult


logger = logging.getLogger("pra.tracer")

_SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "token",
    "authorization",
    "password",
    "secret",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sanitize(obj):
    if isinstance(obj, dict):
        return {
            k: ("***" if str(k).lower() in _SENSITIVE_KEYS else _sanitize(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_sanitize(item) for item in obj]
    return obj


@dataclass
class TraceContext:
    trace_id: str
    timestamp: str
    start_perf: float
    input: dict
    intent: str = ""
    capability: str = ""
    skill: str | None = None

    def to_dict(self) -> dict:
        return _sanitize(
            {
                "trace_id": self.trace_id,
                "timestamp": self.timestamp,
                "input": self.input,
                "intent": self.intent,
                "capability": self.capability,
                "skill": self.skill,
            }
        )


@dataclass
class TraceRecord:
    trace_id: str
    timestamp: str
    input: dict
    intent: str
    capability: str
    skill: str | None
    retrieval_hits: list
    citations: list
    output: dict
    termination_reason: str
    duration_ms: int
    error: dict | None

    def to_dict(self) -> dict:
        return _sanitize(
            {
                "trace_id": self.trace_id,
                "timestamp": self.timestamp,
                "input": self.input,
                "intent": self.intent,
                "capability": self.capability,
                "skill": self.skill,
                "retrieval_hits": self.retrieval_hits,
                "citations": self.citations,
                "output": self.output,
                "termination_reason": self.termination_reason,
                "duration_ms": self.duration_ms,
                "error": self.error,
            }
        )


class Tracer:
    def __init__(self, config) -> None:
        self.config = config
        self.runs_dir = Path(config.paths.traces_runs)
        self.traces_dir = Path(config.paths.traces_dir)

    def begin(self, request: AgentRequest) -> TraceContext:
        input_obj = {
            "query": request.query,
            "paper_ids": list(request.paper_ids),
            "mode": request.mode,
            "action": request.action,
        }
        return TraceContext(
            trace_id=uuid.uuid4().hex,
            timestamp=_now_iso(),
            start_perf=time.perf_counter(),
            input=input_obj,
        )

    def finish(
        self,
        context: TraceContext,
        result: CapabilityResult,
        termination_reason: str,
    ) -> TraceRecord:
        duration_ms = int((time.perf_counter() - context.start_perf) * 1000)
        record = TraceRecord(
            trace_id=context.trace_id,
            timestamp=context.timestamp,
            input=context.input,
            intent=context.intent,
            capability=context.capability,
            skill=context.skill,
            retrieval_hits=result.retrieval_hits or [],
            citations=result.citations or [],
            output=result.output or {},
            termination_reason=termination_reason,
            duration_ms=duration_ms,
            error=result.error,
        )
        self._write(record)
        return record

    def _write(self, record: TraceRecord) -> None:
        payload = record.to_dict()
        try:
            self.runs_dir.mkdir(parents=True, exist_ok=True)
            run_path = self.runs_dir / f"{record.trace_id}.json"
            with run_path.open("w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
        except OSError as exc:
            logger.warning("写 trace runs 失败：%s", exc)

        if record.capability in ("qa", "card", "compare"):
            try:
                self.traces_dir.mkdir(parents=True, exist_ok=True)
                sample_path = self.traces_dir / f"{record.capability}_trace.json"
                with sample_path.open("w", encoding="utf-8") as fh:
                    json.dump(payload, fh, ensure_ascii=False, indent=2)
            except OSError as exc:
                logger.warning("写 trace 样例失败：%s", exc)
"""单 Agent 编排（判意图→选能力→执行→终止→兜底，spec 5.5 / design 2.1.3.1 / 2.3.6）。

- 唯一调度点；任何分支都写 trace。
- 能力异常兜底 E_INTERNAL；超范围转 unsupported 并附能力清单。
- 永不向接口层抛业务异常。
"""

from __future__ import annotations

from backend.agent.capabilities import (
    AgentRequest,
    CapabilityResult,
    RequestContext,
    build_registry,
)
from backend.agent.intent import detect_intent
from backend.errors import AppError, E_INTERNAL, E_UNSUPPORTED
from backend.trace.tracer import Tracer


SUPPORTED_CAPABILITIES = ["qa", "card", "compare", "metadata"]

_SKILL_FOR_INTENT = {
    "card": "paper-quick-read",
    "compare": "paper-compare",
}


class Orchestrator:
    def __init__(self, config, index, retriever, llm, tracer=None, registry=None) -> None:
        self.config = config
        self.index = index
        self.retriever = retriever
        self.llm = llm
        self.tracer = tracer or Tracer(config)
        self.registry = registry if registry is not None else build_registry()

    def handle(self, request: AgentRequest) -> dict:
        trace_ctx = self.tracer.begin(request)
        context = RequestContext(
            config=self.config,
            index=self.index,
            retriever=self.retriever,
            llm=self.llm,
            tracer=self.tracer,
            trace_context=trace_ctx,
        )
        try:
            intent_result = detect_intent(request)
            trace_ctx.intent = intent_result.intent
            intent = intent_result.intent

            if intent == "unsupported":
                trace_ctx.capability = "unsupported"
                trace_ctx.skill = None
                result = CapabilityResult(
                    ok=False,
                    output={"supported_capabilities": SUPPORTED_CAPABILITIES},
                    termination_reason="unsupported",
                    error={
                        "code": E_UNSUPPORTED,
                        "message": "暂不支持该请求，可支持：问答/速读卡/对比/元数据",
                        "supported_capabilities": SUPPORTED_CAPABILITIES,
                    },
                )
                return self._finalize(trace_ctx, result)

            capability = self.registry.get(intent)
            if capability is None:
                trace_ctx.capability = intent
                result = CapabilityResult(
                    ok=False,
                    termination_reason="unsupported",
                    error={
                        "code": E_UNSUPPORTED,
                        "message": f"能力 {intent} 未实现",
                        "supported_capabilities": SUPPORTED_CAPABILITIES,
                    },
                )
                return self._finalize(trace_ctx, result)

            trace_ctx.capability = capability.name
            trace_ctx.skill = _SKILL_FOR_INTENT.get(intent)
            result = capability.execute(request, context)
            return self._finalize(trace_ctx, result)

        except AppError as exc:
            result = CapabilityResult(
                ok=False, termination_reason=exc.termination_reason, error=exc.to_dict()
            )
            return self._finalize(trace_ctx, result)
        except Exception as exc:  # 未捕获异常兜底
            result = CapabilityResult(
                ok=False,
                termination_reason="error",
                error={"code": E_INTERNAL, "message": f"处理失败：{exc}"},
            )
            return self._finalize(trace_ctx, result)

    def _finalize(self, trace_ctx, result: CapabilityResult) -> dict:
        record = self.tracer.finish(trace_ctx, result, result.termination_reason)
        retrieval_hits = result.retrieval_hits or []
        if result.ok:
            return {
                "ok": True,
                "data": result.output,
                "error": None,
                "retrieval_hits": retrieval_hits,
                "trace_id": record.trace_id,
            }
        error = result.error or {"code": E_INTERNAL, "message": "处理失败"}
        return {
            "ok": False,
            "data": None,
            "error": error,
            "retrieval_hits": retrieval_hits,
            "trace_id": record.trace_id,
        }
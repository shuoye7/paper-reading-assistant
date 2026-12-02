"""统一错误码与业务异常定义（spec 第 11 章）。

设计约束：能力层只抛 AppError（携带 code/message/http_status/termination_reason），
不关心 HTTP 细节；接口层负责将 AppError 映射为 HTTP 状态码与统一响应信封。
"""

from __future__ import annotations


E_INPUT_INVALID = "E_INPUT_INVALID"
E_UNKNOWN_PAPER = "E_UNKNOWN_PAPER"
E_NOT_INDEXED = "E_NOT_INDEXED"
E_NO_EVIDENCE = "E_NO_EVIDENCE"
E_COMPARE_RANGE = "E_COMPARE_RANGE"
E_TOO_MANY_PAPERS = "E_TOO_MANY_PAPERS"
E_UNSUPPORTED = "E_UNSUPPORTED"
E_CATALOG_ERROR = "E_CATALOG_ERROR"
E_INTERNAL = "E_INTERNAL"
E_PARSE_FAILED = "E_PARSE_FAILED"


DEFAULT_MESSAGES = {
    E_INPUT_INVALID: "输入不合法：不能为空或超长",
    E_UNKNOWN_PAPER: "未知论文标识",
    E_NOT_INDEXED: "该论文尚未建立索引",
    E_NO_EVIDENCE: "未找到可回溯依据",
    E_COMPARE_RANGE: "对比需要 2–5 篇论文",
    E_TOO_MANY_PAPERS: "一次最多处理 10 篇",
    E_UNSUPPORTED: "暂不支持该请求",
    E_CATALOG_ERROR: "元数据目录不可用",
    E_INTERNAL: "处理失败",
    E_PARSE_FAILED: "PDF 无法解析",
}

DEFAULT_HTTP_STATUS = {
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

DEFAULT_TERMINATION = {
    E_INPUT_INVALID: "error",
    E_UNKNOWN_PAPER: "error",
    E_NOT_INDEXED: "error",
    E_NO_EVIDENCE: "no_evidence",
    E_COMPARE_RANGE: "out_of_range",
    E_TOO_MANY_PAPERS: "out_of_range",
    E_UNSUPPORTED: "unsupported",
    E_CATALOG_ERROR: "error",
    E_INTERNAL: "error",
    E_PARSE_FAILED: "error",
}


class AppError(Exception):
    """统一业务异常。"""

    def __init__(
        self,
        code: str,
        message: str | None = None,
        http_status: int | None = None,
        termination_reason: str | None = None,
    ) -> None:
        self.code = code
        self.message = message or DEFAULT_MESSAGES.get(code, "处理失败")
        self.http_status = (
            http_status if http_status is not None else DEFAULT_HTTP_STATUS.get(code, 500)
        )
        self.termination_reason = (
            termination_reason
            if termination_reason is not None
            else DEFAULT_TERMINATION.get(code, "error")
        )
        super().__init__(self.message)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}

    def __str__(self) -> str:  # pragma: no cover - 便于日志
        return f"{self.code}: {self.message}"


class CatalogError(AppError):
    """元数据目录缺失或损坏。"""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(E_CATALOG_ERROR, message)
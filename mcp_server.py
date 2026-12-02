"""标准库实现的 stdio JSON-RPC 2.0 MCP server（spec 5.4 / 9 / 14.4，design 3.6）。

支持方法：initialize / tools/list / tools/call（另兼容 notifications/initialized）。
工具：query_paper_metadata（复用 backend/tools/metadata_tool.py），参数 paper_id 可选。
逐行读取 stdin、逐行写回 stdout；不使用任何第三方库，不联网。

用法（stdio）：
    python mcp_server.py
MCP 客户端配置见 mcp_settings.example.json。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.tools.metadata_tool import query_paper_metadata  # noqa: E402


SERVER_NAME = "paper-reading-assistant"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "query_paper_metadata",
        "description": "从本地 papers/catalog.json 查询论文元数据（标题/作者/年份/出版物/PDF 路径），不联网。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "paper_id": {
                    "type": "string",
                    "description": "论文标识（dpr/fid/rag/realm/atlas），缺省返回全部",
                }
            },
            "required": [],
        },
    }
]


class RpcError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _tool_call_result(name: str, arguments: dict) -> dict:
    if name != "query_paper_metadata":
        raise RpcError(-32602, f"未知工具：{name}")
    if not isinstance(arguments, dict):
        raise RpcError(-32602, "arguments 必须是对象")
    paper_id = arguments.get("paper_id")
    if paper_id is not None and not isinstance(paper_id, str):
        raise RpcError(-32602, "paper_id 必须是字符串")

    result = query_paper_metadata(paper_id)
    text = json.dumps(result, ensure_ascii=False)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": not bool(result.get("ok")),
    }


def handle(request: dict):
    """处理单条 JSON-RPC 请求，返回 result；通知返回 None。"""
    method = request.get("method")
    params = request.get("params") or {}

    if method == "initialize":
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        if not isinstance(params, dict):
            raise RpcError(-32602, "params 必须是对象")
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str):
            raise RpcError(-32602, "缺少工具名 name")
        return _tool_call_result(name, arguments)
    if method == "ping":
        return {}
    raise RpcError(-32601, f"未知方法：{method}")


def _write(message: dict) -> None:
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _error(mid, code: int, message: str) -> None:
    _write({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}})


def serve() -> int:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            _error(None, -32700, "Parse error")
            continue
        if not isinstance(request, dict):
            _error(None, -32600, "Invalid Request")
            continue

        is_notification = "id" not in request
        mid = request.get("id")
        try:
            result = handle(request)
        except RpcError as exc:
            if not is_notification:
                _error(mid, exc.code, exc.message)
            continue
        except Exception as exc:  # 内部错误
            if not is_notification:
                _error(mid, -32603, f"Internal error: {exc}")
            continue

        if is_notification:
            continue
        _write({"jsonrpc": "2.0", "id": mid, "result": result})
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
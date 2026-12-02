"""标准库 http.server REST 服务 + 前端静态托管（spec 7.4 / design 2.1.2 / 2.2.2.1）。

启动：python -m backend.server [--host 127.0.0.1] [--port 8000]
"""

from __future__ import annotations

import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from backend.api.handlers import (
    handle_agent,
    handle_card,
    handle_compare,
    handle_health,
    handle_metadata,
    handle_papers,
    handle_qa,
)
from backend.api.routes import API_ROUTES
from backend.config import ensure_runtime_dirs, load_config
from backend.ingest.indexer import load_index
from backend.llm.client import LLMClient
from backend.retrieval.retriever import Retriever
from backend.trace.tracer import Tracer
from backend.agent.orchestrator import Orchestrator


class AppState:
    def __init__(self) -> None:
        self.config = load_config()
        ensure_runtime_dirs(self.config)
        self.index = load_index(self.config.paths.index)
        self.retriever = Retriever(self.index)
        self.llm = LLMClient(self.config)
        self.tracer = Tracer(self.config)
        self.orchestrator = Orchestrator(
            self.config, self.index, self.retriever, self.llm, self.tracer
        )
        self.frontend_dir = Path(self.config.paths.frontend_dir)


def _json_bytes(payload) -> bytes:
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "PaperReadingAssistant/1.0"
    state: AppState = None  # 由 make_server 注入

    def log_message(self, fmt: str, *args) -> None:  # 降低噪声
        return

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status: int, payload) -> None:
        self._send(status, _json_bytes(payload), "application/json; charset=utf-8")

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:  # noqa: N802
        self._route("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._route("POST")

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            length = 0
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        if not raw:
            return {}
        data = json.loads(raw.decode("utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}

    def _route(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            self._handle_api(method, path, parse_qs(parsed.query))
        elif method == "GET":
            self._serve_static(path)
        else:
            self._send_json(404, {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": "Not Found"}, "trace_id": ""})

    def _handle_api(self, method: str, path: str, params: dict) -> None:
        action = API_ROUTES.get((method, path))
        if action is None:
            self._send_json(
                404,
                {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": "未知接口"}, "trace_id": ""},
            )
            return

        state = self.state
        try:
            if action == "health":
                status, env = handle_health(state)
            elif action == "papers":
                status, env = handle_papers(state)
            elif action == "metadata":
                status, env = handle_metadata(state, params)
            else:
                body = self._read_body()
                if action == "agent":
                    status, env = handle_agent(state, body)
                elif action == "qa":
                    status, env = handle_qa(state, body)
                elif action == "card":
                    status, env = handle_card(state, body)
                elif action == "compare":
                    status, env = handle_compare(state, body)
                else:
                    status, env = 404, {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": "未知 action"}, "trace_id": ""}
            self._send_json(status, env)
        except json.JSONDecodeError:
            self._send_json(
                400,
                {"ok": False, "data": None, "error": {"code": "E_INPUT_INVALID", "message": "请求体不是合法 JSON"}, "trace_id": ""},
            )
        except Exception as exc:  # 服务层兜底
            self._send_json(
                500,
                {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": f"处理失败：{exc}"}, "trace_id": ""},
            )

    def _serve_static(self, path: str) -> None:
        frontend = self.state.frontend_dir
        rel = path.lstrip("/")
        if rel == "":
            rel = "index.html"
        target = (frontend / rel).resolve()
        try:
            target.relative_to(frontend.resolve())
        except ValueError:
            self._send_json(403, {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": "禁止访问"}, "trace_id": ""})
            return
        if not target.exists() or not target.is_file():
            self._send_json(404, {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": "文件不存在"}, "trace_id": ""})
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type += "; charset=utf-8"
        try:
            body = target.read_bytes()
        except OSError as exc:
            self._send_json(500, {"ok": False, "data": None, "error": {"code": "E_INTERNAL", "message": str(exc)}, "trace_id": ""})
            return
        self._send(200, body, content_type)


def make_server(host: str, port: int, state: AppState) -> ThreadingHTTPServer:
    handler_cls = type("BoundHandler", (Handler,), {"state": state})
    return ThreadingHTTPServer((host, port), handler_cls)


def main() -> int:
    parser = argparse.ArgumentParser(description="文献阅读与整理助手 REST 服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    state = AppState()
    server = make_server(args.host, args.port, state)
    print(f"[server] listening on http://{args.host}:{args.port}")
    print(f"[server] mode={state.config.mode} papers={len(state.index.papers)} chunks={len(state.index.chunks)}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[server] shutting down")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
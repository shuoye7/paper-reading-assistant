"""MCP 自检：以 stdio 启动 mcp_server.py，依次调用 initialize/tools/list/tools/call，
并把脱敏调用记录写入 evidence/mcp-call.json（spec 14.4，T30）。

运行：python scripts/check_mcp.py
"""

from __future__ import annotations

import datetime
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

EVIDENCE_DIR = PROJECT_ROOT / "evidence"
SENSITIVE_KEYS = {"api_key", "apikey", "token", "authorization", "password", "secret"}


def _redact(obj):
    if isinstance(obj, dict):
        return {
            k: ("***" if str(k).lower() in SENSITIVE_KEYS else _redact(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_redact(item) for item in obj]
    return obj


def _summarize(kind: str, result):
    if result is None:
        return None
    if kind == "initialize":
        return {
            "protocolVersion": result.get("protocolVersion"),
            "serverInfo": result.get("serverInfo"),
            "capabilities": result.get("capabilities"),
        }
    if kind == "tools/list":
        return {"tools": [t.get("name") for t in result.get("tools", [])]}
    if kind == "tools/call":
        content = result.get("content") or []
        text = content[0].get("text") if content else ""
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            parsed = text
        if isinstance(parsed, dict) and isinstance(parsed.get("data"), list):
            data = parsed["data"]
            return {
                "isError": result.get("isError"),
                "count": len(data),
                "first_paper": data[0].get("paper_id") if data else None,
            }
        return {"isError": result.get("isError")}
    return result


def main() -> int:
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "check_mcp", "version": "1.0"},
            },
        },
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "query_paper_metadata", "arguments": {"paper_id": "dpr"}},
        },
    ]
    input_text = "\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n"
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "mcp_server.py")],
        input=input_text,
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
        timeout=60,
    )

    responses = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        responses[msg.get("id")] = msg

    labels = {1: "initialize", 2: "tools/list", 3: "tools/call"}
    exchanges = []
    ok_all = True
    for req in requests:
        resp = responses.get(req["id"])
        ok = resp is not None and "result" in resp
        ok_all = ok_all and ok
        exchanges.append(
            {
                "request": {"method": req["method"], "params": _redact(req["params"])},
                "response_summary": _summarize(labels[req["id"]], resp.get("result") if resp else None),
                "ok": ok,
            }
        )

    record = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "transport": "stdio",
        "server": "paper-reading-assistant/mcp_server.py",
        "redacted": True,
        "exchanges": exchanges,
        "stderr": (proc.stderr or "").strip()[:2000],
    }
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "mcp-call.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[check_mcp] ok={ok_all} -> evidence/mcp-call.json")
    for exchange in exchanges:
        print(f"[check_mcp] {exchange['request']['method']}: ok={exchange['ok']}")
    if not ok_all:
        print(proc.stdout)
        print(proc.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
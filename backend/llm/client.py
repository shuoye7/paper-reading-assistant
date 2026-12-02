"""LLM 客户端：online 调用与 offline 降级（spec 4.2 / 5.1.3，design 2.2.2(6) / 2.3.7）。

- is_online()：仅当配置为 online 且有 key 且不在冷却期时返回 True。
- generate()：online 时用标准库 urllib 调 OpenAI 兼容接口；超时/异常/非法输出降级 offline。
- 强制 offline 时绝不发起任何网络请求。
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from backend.config import AppConfig


@dataclass
class LLMResult:
    ok: bool
    mode: str  # online / offline / degraded
    text: str = ""
    warning: str | None = None
    error: str | None = None


class LLMClient:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._fail_count = 0
        self._cooldown_until = 0.0

    def is_online(self) -> bool:
        if not self.config.is_online():
            return False
        return time.time() >= self._cooldown_until

    def _build_prompt(self, task: str, query: str, fragments: list) -> str:
        snippet_lines = []
        for frag in fragments:
            snippet_lines.append(
                f"[{frag.chunk_id}] (p.{frag.page}) {frag.text or frag.snippet}"
            )
        context = "\n".join(snippet_lines) if snippet_lines else "(无片段)"
        return (
            "你是一个只做文献摘录与结构化的助手。只能使用给定的论文片段作答，"
            "禁止引入外部知识或编造内容，禁止改写原文。回答中若引用事实，必须标注对应的 "
            "chunk_id。\n"
            f"任务类型：{task}\n问题：{query}\n可用片段：\n{context}\n"
            "请输出 JSON：{\"text\": \"...\", \"citations\": [\"chunk_id\", ...]}"
        )

    def _call_online(self, prompt: str) -> str:
        base_url = self.config.llm.base_url.rstrip("/")
        url = f"{base_url}/chat/completions"
        payload = {
            "model": self.config.llm.model,
            "messages": [
                {"role": "system", "content": "你只根据给定片段做摘录，不编造。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.0,
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.config.llm.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.timeouts.llm_timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        parsed = json.loads(body)
        return parsed["choices"][0]["message"]["content"]

    def generate(
        self,
        task: str,
        query: str,
        fragments: list,
        output_schema: str = "text",
    ) -> LLMResult:
        if not self.is_online():
            return LLMResult(ok=False, mode="offline", warning="offline_mode")

        prompt = self._build_prompt(task, query, fragments)
        attempts = 1 + max(0, self.config.timeouts.llm_max_retries)
        last_error = None
        for _ in range(attempts):
            try:
                text = self._call_online(prompt)
                if not text or not text.strip():
                    last_error = "empty_output"
                    continue
                self._fail_count = 0
                return LLMResult(ok=True, mode="online", text=text)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_error = f"network:{exc}"
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                last_error = f"invalid_output:{exc}"

        self._fail_count += 1
        if self._fail_count >= 3:
            self._cooldown_until = time.time() + 60
        warning = "invalid_llm_output" if last_error and "invalid" in last_error else "degraded_to_offline"
        return LLMResult(ok=False, mode="degraded", warning=warning, error=last_error)
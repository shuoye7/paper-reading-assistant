"""配置加载（唯一配置来源 config.json，offline 回退）。

设计要点（design 2.2.2(1)）：
- 只读取项目根目录下的 config.json；文件缺失或 JSON 非法时回退 offline，不抛异常。
- 返回不可变配置对象；不修改环境变量。
- 路径全部基于项目根（backend 包的上级目录）解析，保证任意 CWD 下可用。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field, replace
from pathlib import Path


logger = logging.getLogger("pra.config")

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _root() -> Path:
    return PROJECT_ROOT


@dataclass(frozen=True)
class LlmConfig:
    provider: str = "openai"
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    mode: str = "auto"


@dataclass(frozen=True)
class PathConfig:
    project_root: Path = field(default_factory=_root)
    catalog: Path = field(default_factory=lambda: _root() / "papers" / "catalog.json")
    pdf_dir: Path = field(default_factory=lambda: _root() / "papers" / "pdf")
    index: Path = field(default_factory=lambda: _root() / "data" / "index" / "index.json")
    traces_dir: Path = field(default_factory=lambda: _root() / "traces")
    traces_runs: Path = field(default_factory=lambda: _root() / "traces" / "runs")
    frontend_dir: Path = field(default_factory=lambda: _root() / "frontend")


@dataclass(frozen=True)
class TimeoutConfig:
    llm_timeout: float = 8.0
    llm_max_retries: int = 1


@dataclass(frozen=True)
class AppConfig:
    mode: str = "offline"
    llm: LlmConfig = field(default_factory=LlmConfig)
    paths: PathConfig = field(default_factory=PathConfig)
    timeouts: TimeoutConfig = field(default_factory=TimeoutConfig)

    def is_online(self) -> bool:
        return self.mode == "online" and bool(self.llm.api_key)


def _resolve_mode(requested_mode: str, api_key: str) -> str:
    """模式决策：显式 offline 优先；显式 online 需有 key；auto 依据 key 判定。"""
    requested_mode = (requested_mode or "auto").lower()
    if requested_mode == "offline":
        return "offline"
    if requested_mode == "online":
        return "online" if api_key else "offline"
    return "online" if api_key else "offline"


def load_config(path: str | Path | None = None) -> AppConfig:
    """读取 config.json，缺失或非法时回退 offline。"""
    cfg_path = Path(path) if path is not None else (_root() / "config.json")
    default = AppConfig()

    if not cfg_path.exists():
        logger.info("config.json 不存在，使用 offline 配置：%s", cfg_path)
        return default

    try:
        with cfg_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("config.json 无法解析（%s），回退 offline", exc)
        return default

    if not isinstance(raw, dict):
        logger.warning("config.json 顶层不是对象，回退 offline")
        return default

    llm_raw = raw.get("llm") or {}
    if not isinstance(llm_raw, dict):
        llm_raw = {}
    llm = LlmConfig(
        provider=str(llm_raw.get("provider", default.llm.provider)),
        api_key=str(llm_raw.get("api_key", "") or ""),
        base_url=str(llm_raw.get("base_url", default.llm.base_url)),
        model=str(llm_raw.get("model", default.llm.model)),
        mode=str(llm_raw.get("mode", "auto")),
    )

    timeouts_raw = raw.get("timeouts") or {}
    if not isinstance(timeouts_raw, dict):
        timeouts_raw = {}
    try:
        llm_timeout = float(timeouts_raw.get("llm_timeout", default.timeouts.llm_timeout))
    except (TypeError, ValueError):
        llm_timeout = default.timeouts.llm_timeout
    try:
        llm_max_retries = int(
            timeouts_raw.get("llm_max_retries", default.timeouts.llm_max_retries)
        )
    except (TypeError, ValueError):
        llm_max_retries = default.timeouts.llm_max_retries
    timeouts = TimeoutConfig(llm_timeout=llm_timeout, llm_max_retries=llm_max_retries)

    mode = _resolve_mode(llm.mode, llm.api_key)
    return AppConfig(mode=mode, llm=llm, paths=default.paths, timeouts=timeouts)


def ensure_runtime_dirs(config: AppConfig) -> None:
    """确保运行期目录存在（索引目录、trace 目录）。"""
    for d in (
        config.paths.index.parent,
        config.paths.traces_dir,
        config.paths.traces_runs,
    ):
        Path(d).mkdir(parents=True, exist_ok=True)
# 提示词摘要：编码实现

> 本文件沉淀本项目"编码实现"阶段的开发提示词摘要（性质为摘要，不含任何密钥）。

## 目标

按 `design.md` 六层架构在空项目中实现后端、前端、Skills、脚本、测试与文档，保证 offline 可用、引用可回溯。

## 使用的提示词要点

1. **技术约束**：Python 3.12+ 标准库优先 + `pypdf`；原生 HTML/CSS/JS 无构建；offline 默认可用；不联网；不改写原文。
2. **分层单向依赖**：L5 表现 / L4 接口 / L3 编排 / L2 能力 / L1 领域服务 / L0 基础；能力之间禁止相互 import。
3. **先检索后生成**：所有回答路径先过 `Retriever`；生成只消费片段。
4. **引用不可伪造**：统一 `validate_citations`（chunk_id 存在、论文一致、页码一致）。
5. **单 Agent 封闭意图**：qa/card/compare/metadata/unsupported，规则化判定。
6. **目录与数据契约**：`papers/catalog.json`、`data/index/index.json`、REST 7 端点、trace 12 字段。
7. **测试**：`unittest` + fixtures，不依赖真实 PDF（pypdf 缺失时 skip）；覆盖解析/切分/索引/检索/校验/能力/编排/接口/trace。
8. **前端安全**：所有动态文本用 `textContent`/`createElement`，`?mock=1` 演示。

## 产出

- `backend/`（六层）、`frontend/`（index/styles/app/mock-data）、`skills/*/SKILL.md`、`scripts/`、`tests/`、`README.md`、`docs/`。

## 约束

不新增除 pypdf 外的第三方依赖；不提交 `config.json`；不在日志/trace/README 出现任何 Key。
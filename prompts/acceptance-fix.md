# 提示词摘要：验收修复

> 本文件沉淀本轮"验收修复"阶段的开发提示词摘要（性质为摘要，不含任何密钥）。

## 背景

5 篇真实 PDF 已入 `papers/pdf/`，真实索引 83 页 / 243 chunks；全量测试 56/56 通过。页面与接口验收发现速读卡/对比质量、忽略规则、MCP 缺失、证据与文档不足等问题。

## 使用的提示词要点（对应 T26–T35）

1. **速读卡质量（T26）**：五维度专属检索词（研究问题 problem/question/challenge；方法 we propose/model/encoder/retriever/training method；数据 dataset/training/dev/test/benchmark/corpus；主要结论 results/conclusion/improve/outperform/achieve；局限 limitation/future work/not/only）；完整句优先、去句首截断半句、合并空白、修复 ﬁ/ﬂ 连字；字段与 evidence 页/chunk 一致；占位「未在检索片段中找到可靠依据」。
2. **对比表质量（T27）**：复用上述维度检索/摘句；每单元格对应「论文×维度」双一致；缺证据留空说明；禁止跨字段/跨论文借用。
3. **忽略规则（T28）**：只忽略运行临时物，保留 `data/index/index.json`、`traces/*.json`、`traces/runs/*.json`。
4. **真实 MCP server（T29/T30）**：标准库 stdio JSON-RPC（initialize/tools/list/tools/call），工具 `query_paper_metadata`，复用 metadata_tool；新增 `mcp_server.py`、`mcp_settings.example.json`、`scripts/check_mcp.py`，实跑并把脱敏记录写 `evidence/mcp-call.json`。
5. **交付沉淀（T31/T32）**：`prompts/` 三类摘要、`evidence/codearts-usage.md` 时间线。
6. **文档与验收（T33/T34/T35）**：更新 test-report/acceptance-evidence/README（真实数据），运行 4 条验证命令并抽查质量。

## 约束

不修改 `papers/pdf/`；不联网；不提交 Key；不用演示数据覆盖真实索引。
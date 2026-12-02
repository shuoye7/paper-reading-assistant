# 验收证据清单（acceptance-evidence.md）

> 逐条映射验收标准 A1–A11 到真实产物（文件/命令/输出）。本轮基于 5 篇真实 PDF、真实索引（83 页 / 243 chunks）、真实 trace 与 MCP 调用给出最终结论。

| 编号 | 验收项 | 证据位置 | 复现方式 | 结论 |
| --- | --- | --- | --- | --- |
| A1 | 5 篇 PDF 可解析建立索引，chunk 五字段完整、幂等 | `data/index/index.json`（5 篇 / 83 页 / 243 chunks）、`backend/ingest/*`、`tests/test_indexer.py`、`tests/test_chunker.py`、`tests/test_pdf_parser.py` | `python scripts/build_index.py`；`python -m unittest tests.test_indexer tests.test_chunker tests.test_pdf_parser` | 已满足（真实 243 chunks，重复构建幂等） |
| A2 | 问答至少 1 条可回溯引用、不伪造 | `traces/qa_trace.json`（3 条引用）、`tests/test_qa.py` | `python scripts/generate_traces.py`；`python -m unittest tests.test_qa` | 已满足 |
| A3 | 速读卡五字段齐全、语义一致、完整句、证据页码 | `traces/card_trace.json`（5 条引用）、`backend/retrieval/dimension.py`、`backend/capabilities/card.py`、`tests/test_card.py`、`tests/test_dimension.py` | 生成真实 trace 并抽查 DPR 五字段（研究问题/方法/数据/主要结论/局限均对齐、无 `ectors.` 类碎片） | 已满足（质量抽查通过） |
| A4 | 对比 2–5 篇、逐格带来源、论文×维度双一致 | `traces/compare_trace.json`（15 条引用）、`backend/capabilities/compare.py`、`tests/test_compare.py` | 生成真实 trace（dpr/fid/rag）并抽查「方法/数据集/主要结论/局限」无错配、缺证据不借用 | 已满足（质量抽查通过） |
| A5 | 元数据工具可独立调用（函数 / REST / MCP） | `backend/tools/metadata_tool.py`、`GET /api/metadata`、`mcp_server.py`、`mcp_settings.example.json`、`scripts/check_mcp.py`、`evidence/mcp-call.json`、`tests/test_metadata.py`、`tests/test_mcp.py` | `python scripts/check_mcp.py`（initialize/tools/list/tools/call 均 ok） | 已满足（真实 stdio MCP server + 脱敏调用记录） |
| A6 | 两个 Skill 有触发说明与触发记录 | `skills/paper-quick-read/SKILL.md`、`skills/paper-compare/SKILL.md`、`traces/card_trace.json`（`skill=paper-quick-read`）、`traces/compare_trace.json`（`skill=paper-compare`） | 查看 trace 的 `skill` 字段 | 已满足 |
| A7 | 至少 3 条真实 trace 可复现、引用可配合索引回溯、traces 可提交 | `traces/qa_trace.json`、`traces/card_trace.json`、`traces/compare_trace.json`、`.gitignore` | `python scripts/generate_traces.py`；`git check-ignore -v traces/qa_trace.json`（应无输出） | 已满足（qa3/card5/compare15 全部可回溯） |
| A8 | 自动化测试 + 测试报告 + 验收证据 + prompts/evidence | `tests/`（78 项）、`docs/test-report.md`、`docs/acceptance-evidence.md`、`prompts/*.md`、`evidence/codearts-usage.md` | `python -m unittest discover -s tests -v`（78/78 通过） | 已满足 |
| A9 | README 可零依赖启动，含 MCP/evidence/prompts/验收命令 | `README.md`、`frontend/`、`mcp_server.py` | 按 README 步骤启动并调用；含 MCP 启动命令 | 已满足 |
| A10 | 输入校验 / 注入防护 / 纯文本 DOM / config 忽略且保留 traces/index | `backend/api/validation.py`、`tests/test_validation.py`、`frontend/app.js`（textContent）、`.gitignore` | `python -m unittest tests.test_validation`；检查 `.gitignore` 忽略 `config.json` 且保留 `data/index/index.json`、`traces/*.json` | 已满足 |
| A11 | 无 Key 时四能力均可用 | `backend/llm/client.py`、`backend/llm/mock.py`、`tests/test_llm.py`、`tests/test_agent_flow.py` | 无 `config.json` 时运行测试与进程内 handlers，问答/速读卡/对比/元数据均可用 | 已满足 |

## 附：本轮实测记录

- `python -m unittest discover -s tests -v` → `Ran 78 tests ... OK`（78/78，无 skip；pypdf 已安装）。
- `python scripts/build_index.py` → `papers=5 pages=83 chunks=243`（5 篇：dpr, fid, rag, realm, atlas）。
- `python scripts/generate_traces.py` → 使用真实索引；qa 3 / card 5 / compare 15 条引用全部可回溯。
- `python scripts/check_mcp.py` → initialize / tools/list / tools/call 均 `ok=True`，生成 `evidence/mcp-call.json`（redacted=true）。
- 进程内 API 冒烟（不启动常驻服务）→ `/api/health` paper_count=5、chunk_count=243；`/api/qa` 3 条引用；`/api/metadata` dpr 正常。

> 说明：online 大模型真实调用需在 `config.json` 配置有效 Key，属可选增强；offline 路径（无 Key）能力已全部覆盖。

## 第三轮 UI 迭代（A12）

| 编号 | 验收项 | 证据位置 | 复现方式 | 结论 |
| --- | --- | --- | --- | --- |
| A12-1 | 首屏仪表盘；`/api/health` 新增 `page_count`(去重)、`trace_count`(≥3)、`skills_count=2`、`mcp_tool` | `backend/api/handlers.py`、`frontend/index.html`、`frontend/app.js`、`tests/test_api.py::test_health_fields` | `python -m unittest tests.test_api -v`；`GET /api/health` | 已满足（前端加载占位、失败 `--`，不写死） |
| A12-2 | 可交互证据抽屉：citation/evidence/cell.source → 引用按钮；显示论文/页码/chunk/snippet/分数；复制 `DPR, p.5, dpr:p5:c0`；关闭/遮罩/Esc/焦点回归/body 锁滚动；ARIA；无 innerHTML | `frontend/index.html`、`frontend/app.js`、`tests/test_frontend_contract.py` | `python -m unittest tests.test_frontend_contract -v` | 已满足 |
| A12-3 | 视觉：深蓝/蓝/青绿/琥珀；圆角≤8、8px 间距；segmented tabs；对比表 sticky 表头/首列/hover；移动端仪表盘 2 列、抽屉底部不遮满、表格横向滚动 | `frontend/styles.css` | `tests/test_frontend_contract.py` + 页面抽查 | 已满足 |
| A12-4 | 测试与文档更新（`test_api`/`test_frontend_contract`、spec/design/tasks/docs/README） | `tests/`、`spec.md`、`design.md`、`tasks.md`、`docs/`、`README.md` | `python -m unittest discover -s tests -v` | 已满足（78/78） |
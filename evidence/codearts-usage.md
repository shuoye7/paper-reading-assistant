# CodeArts 会话使用记录（evidence/codearts-usage.md）

> 按时间顺序如实记录本次 CodeArts 会话的实际动作与产物，用于过程证据。
> 不编造模型/工具记录，不写入任何密钥。

日期：2026-12-02

## 1. 创建项目与规格驱动开发（spec / design / tasks）

- 在空目录 `paper-reading-assistant/` 启动项目，采用规格驱动开发（SDD）分阶段推进。
- 通过 CodeArts 规格驱动开发子流程（需求 → 设计 → 任务）依次生成并更新：
  - `spec.md`：需求规格（组件定位、DFX、核心能力、EARS 验收、数据契约、trace、A1–A11）。
  - `design.md`：技术设计（六层架构、接口契约、算法机制、目录落地、测试策略、追溯矩阵）。
  - `tasks.md`：依赖排序任务（T01–T25；本轮追加阶段九 T26–T35）。

## 2. 编码实现

- 后端（Python 3.12+ 标准库 + pypdf）：`backend/` 六层（api / agent / capabilities / ingest / retrieval / llm / tools / trace）+ `backend/server.py`。
- 前端（原生 HTML/CSS/JS，无构建）：`frontend/index.html`、`styles.css`、`app.js`、`mock-data.js`（textContent 防 XSS）。
- Skills：`skills/paper-quick-read/SKILL.md`、`skills/paper-compare/SKILL.md`。
- 脚本与测试：`scripts/build_index.py`、`scripts/generate_traces.py`、`tests/`。
- 文档：`README.md`、`docs/test-report.md`、`docs/acceptance-evidence.md`。

## 3. 首轮自动化测试与意图识别修复

- 首次运行 `python -m unittest discover -s tests`：初版 56 项用例。
- 修复意图识别缺陷：将"以问号结尾的短句"判定为 `qa`（`backend/agent/intent.py`），使编排路由正确。
- 修复后 56 项测试全部通过。

## 4. 真实语料与真实索引

- 5 篇真实 PDF 放置于 `papers/pdf/`（DPR/FiD/RAG/REALM/Atlas，未修改这些 PDF）。
- 运行 `python scripts/build_index.py`：得到真实索引 `data/index/index.json`，**5 篇 / 83 页 / 243 chunks**。
- 环境：本地 `.venv` 使用 Python 3.13.9，已安装 pypdf。

## 5. 三条真实 trace

- 运行 `python scripts/generate_traces.py`（使用真实索引，不再用演示数据覆盖）：
  - `traces/qa_trace.json`：3 条引用，全部可回溯。
  - `traces/card_trace.json`：5 条引用，全部可回溯。
  - `traces/compare_trace.json`：15 条引用，全部可回溯。

## 6. 本轮验收修复（T26–T35）

- 速读卡质量（T26）：新增 `backend/retrieval/dimension.py`（维度专属检索 + 完整句摘句 + 连字还原 + 去句首截断 + 强弱词加权 + 数字噪声过滤），改造 `backend/capabilities/card.py`、`backend/llm/mock.py`。
- 对比表质量（T27）：`backend/capabilities/compare.py` 复用 dimension，实现「论文 × 维度」双一致、缺证据留空、不跨篇/跨字段借用。
- `.gitignore`（T28）：只忽略密钥与运行临时物，保留 `data/index/index.json`、`traces/*.json`、`traces/runs/*.json`。
- 真实 MCP server（T29/T30）：新增 `mcp_server.py`（标准库 stdio JSON-RPC：initialize/tools/list/tools/call，工具 `query_paper_metadata`）、`mcp_settings.example.json`、`scripts/check_mcp.py`；实跑并写脱敏记录 `evidence/mcp-call.json`。
- 交付沉淀（T31/T32）：`prompts/spec-sdd.md`、`prompts/coding.md`、`prompts/acceptance-fix.md`；本文件 `evidence/codearts-usage.md`。
- 文档与验收（T33/T34/T35）：更新 `docs/test-report.md`、`docs/acceptance-evidence.md`、`README.md`；运行 4 条有界验证命令并抽查质量。

### 后台服务阻塞与处理

- T35 第一次尝试用后台服务（`python -m backend.server`）做 API 冒烟验证时，该服务进程长期占用任务通道，界面停留在“思考中/后台启动服务”状态。
- 说明：这是后台常驻进程导致的执行通道占用，**不是审批等待**，也无需用户审批。
- 处理：随后终止该步骤，不再启动常驻/后台服务；改为**进程内 handlers** 完成 `/api/health`、`/api/qa`、`/api/metadata` 冒烟，并在此基础上通过了 70 项测试。

## 7. 最终验证结果

- `python -m unittest discover -s tests -v`：**78/78 通过**（原 56 + 验收修复新增 14 + 第三轮 UI 迭代新增 8）。
- `python scripts/build_index.py`：5 篇 / 83 页 / **243 chunks**。
- `python scripts/generate_traces.py`：qa 3 / card 5 / compare 15 条引用，全部可回溯。
- `python scripts/check_mcp.py`：initialize / tools/list / tools/call 均 `ok=True`，生成 `evidence/mcp-call.json`（redacted）。
- 进程内 API 冒烟（不启动常驻服务）：`/api/health` → paper_count=5、chunk_count=243；`/api/qa` 3 条引用；`/api/metadata` dpr 正常。

## 8. 约束遵守

- 未修改 `papers/pdf/` 下 5 篇 PDF。
- 未执行外部网络请求（offline 模式）。
- 未提交任何 API Key；`config.json` 由 `.gitignore` 忽略。
- 未用演示数据覆盖真实索引。

## 9. 第三轮 UI 迭代（CodeArts）

- 本轮需求（两次 UI 迭代合述）：
  - **首屏项目仪表盘**：主内容区顶部横向指标带，展示 论文数 / 总页数 / Chunks / 真实 Trace / 运行模式 / MCP 元数据 六项指标，数据来自 `GET /api/health`，加载中占位、失败显示 `--`，不写死数值。
  - **引用可点击并打开证据抽屉**：问答 citation、速读卡字段 evidence、对比表 `cell.source` 均可点击；点击从右侧打开证据抽屉，显示论文名/ID、页码、chunk_id、完整 snippet、检索分数，并提供「复制引用」（如 `DPR, p.5, dpr:p5:c0`）；支持关闭按钮 / 点击遮罩 / Esc 关闭，打开时锁定 body 滚动、关闭后焦点回到触发按钮。
  - **视觉优化与移动端适配**：深蓝/蓝/青绿/琥珀配色；圆角 ≤ 8px、8px 间距；segmented 标签页；对比表 sticky 表头/首列与行 hover；移动端仪表盘 2 列、抽屉底部弹出不遮满、对比表横向滚动。
- 实际修改文件：`frontend/index.html`、`frontend/app.js`、`frontend/styles.css`、`backend/api/handlers.py`（`/api/health` 新增 `page_count`/`trace_count`/`skills_count`/`mcp_tool` 等字段）、`tests/test_api.py`（`test_health_fields`）、`tests/test_frontend_contract.py`（证据抽屉静态契约，后补 hidden 回归断言，现 7 项），以及相关文档（`README.md`、`docs/test-report.md`、`docs/acceptance-evidence.md`、`prompts/ui-iteration.md`）。
- 回归修补：修复首屏证据抽屉与遮罩误显示为打开、抽屉空白的问题——通用 `.hidden { display: none; }` 被靠后的 `.drawer { display: flex; }` 覆盖；在 `frontend/styles.css` 增加 `#evidence-drawer.hidden`、`#evidence-overlay.hidden` 的 `display: none !important` 最小修复，并在 `tests/test_frontend_contract.py` 增加静态回归断言（校验隐藏规则存在、抽屉/遮罩初始带 `hidden` 属性）。
- 测试情况（如实记录）：CodeArts 内运行完整测试时执行通道卡住，随后中止该步骤；改由独立本地验证，实测 `python -m unittest discover -s tests -v` → `Ran 78 tests ... OK`（本地复核结果，非 CodeArts 会话内结果）。
- 验收截图（本轮重新生成）：`evidence/desktop-initial.png`、`evidence/qa-desktop.png`、`evidence/card-desktop.png`、`evidence/compare-desktop.png`、`evidence/evidence-drawer-desktop.png`、`evidence/mobile-initial.png`。
- 结课项目演示视频：`evidence/video/course-project-demo.mp4`；GitHub 发布附件：`v1.0-course-demo/course-project-demo.mp4`。

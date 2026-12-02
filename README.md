# 文献阅读与整理助手（Paper Reading & Organization Assistant）

面向同一研究主题 **检索增强生成（RAG）** 的 5 篇论文，提供可溯源的**概念问答**、结构化**速读卡**、2–5 篇**横向对比**与**元数据查询**，并附带可独立调用的 **MCP 元数据工具**。

- 计划论文：DPR (arXiv:2004.04906)、FiD (2007.01282)、RAG (2005.11401)、REALM (2002.08909)、Atlas (2208.03299)
- 后端仅 Python 3.12+ 标准库 + `pypdf`；前端原生 HTML/CSS/JS，**无构建步骤**
- **offline 默认可用**：不配置任何 API Key 也能完成问答 / 速读卡 / 对比 / 元数据
- 所有事实性结论均附带论文名、页码与可回看的 `chunk_id`，**不编造、不改写原文**

## 功能

| 功能 | 说明 | 接口 |
| --- | --- | --- |
| 概念问答 | 先检索 PDF 片段再回答，逐条结论附引用 | `POST /api/qa` |
| 速读卡 | 单篇「研究问题/方法/数据/主要结论/局限」+ 证据页码 | `POST /api/card` |
| 横向对比 | 2–5 篇在「方法/数据集/评价指标/主要结论/局限」逐格对比并标来源 | `POST /api/compare` |
| 元数据 | 从本地目录返回标题/作者/年份/出版物/PDF 路径（函数 / REST / MCP 三入口） | `GET /api/metadata` |
| 统一入口 | 单 Agent 判意图后自动分派 qa/card/compare/metadata | `POST /api/agent` |

## 环境要求

- Python 3.12+（本项目实测 3.13，建议使用虚拟环境 `.venv`）
- `pypdf`（仅 PDF 文本提取需要）

## 安装

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## PDF 准备

将 5 篇论文 PDF 放入 `papers/pdf/`，文件名需与 `papers/catalog.json` 中 `pdf_path` 一致：

```
papers/pdf/2004.04906.pdf   # DPR
papers/pdf/2007.01282.pdf   # FiD
papers/pdf/2005.11401.pdf   # RAG
papers/pdf/2002.08909.pdf   # REALM
papers/pdf/2208.03299.pdf   # Atlas
```

> 元数据目录 `papers/catalog.json` 已登记上述 5 篇，可自行补充/修改作者、出版信息等。

## 构建索引

```bash
python scripts/build_index.py
```

输出构建报告（篇数/页数/chunk 数/失败项），生成 `data/index/index.json`（幂等，可重复构建）。5 篇论文约为 **83 页 / 243 chunks**。

## 运行服务

```bash
python -m backend.server                 # 默认 http://127.0.0.1:8000
python -m backend.server --port 8080     # 指定端口
```

浏览器打开 `http://127.0.0.1:8000` 即可使用四个功能区（服务同时托管前端静态资源）。

**纯前端静态演示（无后端）**：

```bash
python -m http.server 8080 -d frontend
# 打开 http://127.0.0.1:8080/?mock=1  （使用内置 mock 数据，页面顶部显示 mock 标识）
```

> 注意：`scripts/generate_traces.py` 使用**真实索引**；它不会用演示数据覆盖真实索引。若未放入 PDF/未建索引，它会提示先运行 `scripts/build_index.py` 并退出（纯前端演示请用上面的 `?mock=1`）。

## API 示例

```bash
# 健康检查
curl http://127.0.0.1:8000/api/health

# 概念问答
curl -X POST http://127.0.0.1:8000/api/qa \
  -H "Content-Type: application/json" \
  -d "{\"query\": \"DPR 的训练数据是什么？\", \"paper_ids\": [\"dpr\"]}"

# 速读卡
curl -X POST http://127.0.0.1:8000/api/card \
  -H "Content-Type: application/json" -d "{\"paper_id\": \"dpr\"}"

# 横向对比（2–5 篇）
curl -X POST http://127.0.0.1:8000/api/compare \
  -H "Content-Type: application/json" -d "{\"paper_ids\": [\"dpr\", \"fid\", \"rag\"]}"

# 元数据
curl "http://127.0.0.1:8000/api/metadata?paper_id=dpr"
```

统一响应信封：`{ "ok": true, "data": {...}, "error": null, "trace_id": "..." }`。

## MCP 元数据工具（标准库 stdio JSON-RPC）

工具名：`query_paper_metadata`，从本地 `papers/catalog.json` 查询，**不联网**、可独立调用。提供三种入口：

1. **内部函数**：`backend/tools/metadata_tool.py` 的 `query_paper_metadata(paper_id=None)`
2. **REST**：`GET /api/metadata?paper_id=dpr`
3. **MCP server**：`mcp_server.py`（标准库实现，stdio 传输，支持 `initialize` / `tools/list` / `tools/call`）

### 启动（stdio）

```bash
python mcp_server.py
```

该进程从 stdin 读取 JSON-RPC 2.0 请求、向 stdout 写回响应，供支持 MCP 的客户端拉起。客户端配置示例见 `mcp_settings.example.json`：

```json
{
  "mcpServers": {
    "paper-reading-assistant": {
      "command": "python",
      "args": ["mcp_server.py"]
    }
  }
}
```

### 自检调用（实际运行并生成脱敏记录）

```bash
python scripts/check_mcp.py
```

脚本会以 stdio 启动 `mcp_server.py`，依次发送 `initialize` → `tools/list` → `tools/call(paper_id="dpr")`，并把脱敏调用记录写入 `evidence/mcp-call.json`。

工具输入 schema：

```json
{
  "name": "query_paper_metadata",
  "inputSchema": {
    "type": "object",
    "properties": { "paper_id": { "type": "string", "description": "可选，缺省返回全部" } },
    "required": []
  }
}
```

单独调用示例：

```bash
python -c "from backend.tools.metadata_tool import query_paper_metadata as q; import json; print(json.dumps(q('dpr'), ensure_ascii=False, indent=2))"
```

## 配置（可选，offline / online）

项目默认 offline，无需任何配置即可使用。若要启用大模型增强：

```bash
cp config.example.json config.json
# 编辑 config.json，填入 llm.api_key、base_url、model，并将 llm.mode 设为 "online"
```

- `config.json` 已被 `.gitignore` 忽略，**切勿提交真实 Key**；仓库仅保留不含 Key 的 `config.example.json`。
- 无 Key 时所有能力自动走 offline 模板；online 调用失败会自动降级 offline 并在响应 `warning` 标注。

## 质量说明（速读卡 / 对比）

速读卡与对比表共用 `backend/retrieval/dimension.py`：

- 维度专属检索词（研究问题/problem·question·challenge；方法/we propose·model·encoder·retriever·training method；数据/dataset·training·dev·test·benchmark·corpus；主要结论/results·conclusion·improve·outperform·achieve；局限/limitation·future work·however·drawback）；
- 完整句优先、丢弃句首截断残句（如 `ectors.`、`been used as…`）、修复 `ﬁ/ﬂ` 连字、过滤图表数字噪声；
- 每个字段/单元格的 `chunk_id` 与页码一致；无可靠依据时速读卡写「未在检索片段中找到可靠依据」、对比留空「未找到依据」，不跨篇/跨字段借用。

## 界面：证据优先的文献研究工作台（第三轮 UI）

- **首屏仪表盘**：主内容区顶部一条横向指标带展示 论文数 / 总页数 / Chunks / 真实 Trace / 运行模式 / MCP 元数据工具，数据来自 `GET /api/health`（`paper_count`、`page_count`、`chunk_count`、`trace_count`、`skills_count`、`mcp_tool`、`mode`）；加载中显示占位、失败显示 `--`，不写死数值。移动端为 2 列。
- **可交互引用证据抽屉**：问答 citation、速读卡字段 evidence、对比表 `cell.source` 都是可点击引用按钮（「论文名 · 第N页 · chunk_id」）。点击从右侧打开证据抽屉，显示论文名/ID、页码、chunk_id、完整 snippet、检索分数，并提供「复制引用」（格式如 `DPR, p.5, dpr:p5:c0`）。支持关闭按钮 / 点击遮罩 / Esc 关闭，打开时锁定 body 滚动，关闭后焦点回到触发按钮；桌面约 400px，移动端为底部抽屉。使用 `role="dialog"`、`aria-modal`、`aria-labelledby`，全部 `textContent` 渲染（无 `innerHTML`）。
- **视觉**：原生零构建，深蓝正文 + 蓝色主操作 + 青绿（引用可用）+ 琥珀（提示/降级）；圆角 ≤ 8px、8px 间距；segmented 标签页；对比表 sticky 表头/首列与行 hover；移动端不整体溢出。

## 测试与验收命令

```bash
# 全量单元测试（78 项）
python -m unittest discover -s tests -v

# 构建真实索引（5 篇 / 83 页 / 243 chunks）
python scripts/build_index.py

# 生成三条真实 trace（qa/card/compare，引用均可回溯）
python scripts/generate_traces.py

# MCP 自检并生成 evidence/mcp-call.json
python scripts/check_mcp.py
```

测试报告见 `docs/test-report.md`，验收证据见 `docs/acceptance-evidence.md`。

## 截图与过程证据

以下是本项目真实验收截图（路径均相对仓库根目录），分别对应相应验收项：

| 截图 | 对应验收 | 说明 |
| --- | --- | --- |
| `evidence/desktop-initial.png` | A9 前端可启动 | 桌面端首屏（左右分栏布局、论文目录与服务状态） |
| `evidence/qa-desktop.png` | A2 概念问答 | 问答结果与逐条可回溯引用（论文名/页码/chunk_id） |
| `evidence/card-desktop.png` | A3 速读卡 | 单篇五字段速读卡与证据页码 |
| `evidence/compare-desktop.png` | A4 横向对比 | 2–5 篇逐格对比表，每格带来源 |
| `evidence/metadata-desktop.png` | A5 元数据 | 本地目录查询标题/作者/年份/出版物 |
| `evidence/evidence-drawer-desktop.png` | A12-2 证据抽屉 | 引用证据抽屉：论文名/页码/chunk_id/snippet/检索分数与复制引用 |
| `evidence/mobile-initial.png` | A9 响应式布局 | 移动端堆叠布局 |
| `evidence/screenshots/codearts-final-summary.png` | A8 过程证据 | CodeArts 会话最终验收汇总 |
| `evidence/screenshots/codearts-fix-session.png` | A8 过程证据 | 验收修复过程记录 |
| `evidence/screenshots/codearts-ui-iteration.png` | A8 过程证据 | 第三轮 UI 迭代 CodeArts 对话与产物记录 |
| `evidence/video/course-project-demo.mp4` | 结课项目演示 | 完整功能流程与最终界面演示视频；GitHub 发布附件同步提供 |

### 桌面端首屏
![桌面端首屏](evidence/desktop-initial.png)

### 概念问答（带引用）
![概念问答](evidence/qa-desktop.png)

### 速读卡
![速读卡](evidence/card-desktop.png)

### 横向对比
![横向对比](evidence/compare-desktop.png)

### 元数据
![元数据](evidence/metadata-desktop.png)

### 引用证据抽屉
![引用证据抽屉](evidence/evidence-drawer-desktop.png)

### 移动端首屏
![移动端首屏](evidence/mobile-initial.png)

### CodeArts 最终验收汇总
![CodeArts 最终验收汇总](evidence/screenshots/codearts-final-summary.png)

### CodeArts 验收修复过程
![CodeArts 验收修复过程](evidence/screenshots/codearts-fix-session.png)

### CodeArts 第三轮 UI 迭代
![CodeArts 第三轮 UI 迭代](evidence/screenshots/codearts-ui-iteration.png)

### 结课项目演示视频
- GitHub 发布附件：[播放或下载结课项目演示视频](https://github.com/shuoye7/paper-reading-assistant/releases/download/v1.0-course-demo/course-project-demo.mp4)
- 仓库内备份：`evidence/video/course-project-demo.mp4`（GitCode 仓库可直接下载）

## 目录说明

```
paper-reading-assistant/
├── backend/                 # 后端（api / agent / capabilities / ingest / retrieval / llm / tools / trace）
│   ├── server.py            # 标准库 http.server 服务 + 前端静态托管
│   ├── config.py            # 配置加载与 offline 回退
│   ├── errors.py            # 统一错误码与异常
│   ├── retrieval/dimension.py  # 共享维度检索/完整句摘句
│   └── ...
├── mcp_server.py            # 标准库 stdio JSON-RPC MCP server
├── mcp_settings.example.json# MCP 客户端配置示例（不含 Key）
├── papers/
│   ├── catalog.json         # 元数据目录（唯一权威来源）
│   └── pdf/                 # 放置 5 篇 PDF
├── data/index/index.json    # 真实派生索引（5 篇 / 83 页 / 243 chunks，可重建）
├── traces/                  # 三条验收 trace + runs/
├── frontend/                # 原生 index.html / styles.css / app.js / mock-data.js
├── skills/                  # paper-quick-read / paper-compare 两个 Skill
├── tests/                   # unittest 用例（78 项）与 fixtures
├── scripts/                 # build_index.py / generate_traces.py / check_mcp.py
├── prompts/                 # 开发提示词摘要（spec-sdd / coding / acceptance-fix）
├── evidence/                # 证据（codearts-usage.md、mcp-call.json）
├── docs/                    # test-report.md / acceptance-evidence.md
├── config.example.json      # 配置示例（不含 Key）
├── requirements.txt         # pypdf
└── README.md
```

## 能力限制（明确不做）

- 不生成论文正文、不改写原文，只做摘录与结构化整理
- 不接入网络搜索或爬虫，元数据只来自本地目录
- 单请求最多处理 10 篇论文
- 单 Agent 流程，不做多 Agent 协作
- 不做模型微调
- 仅本地启动，不含鉴权/多租户

## 常见问题

- **没有 PDF 能跑吗？** 完整能力需先放入真实 PDF 并 `python scripts/build_index.py`；仅页面演示可用 `python -m http.server 8080 -d frontend` 并访问 `?mock=1`。
- **问答提示“未找到依据”？** 说明该问题在已索引片段中没有匹配内容；请确认已建索引且问题与论文相关。
- **为什么没有调用大模型？** 默认 offline；如需 online，请按上文配置 `config.json`。
- **`scripts/generate_traces.py` 报“未检测到真实索引”？** 先运行 `python scripts/build_index.py`（需先将 PDF 放入 `papers/pdf/`）。

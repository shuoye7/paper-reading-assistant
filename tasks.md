# 文献阅读与整理助手 开发任务清单（tasks.md）

> 本文件把 `design.md` 的技术设计拆解为可直接执行、按依赖顺序编号的编码任务，并逐条对齐 `spec.md` 需求编号与验收标准 A1–A11。只做任务规划，不含业务代码。
>
> **技术约束（全程遵守）**：Python 3.12 标准库优先 + 仅 `pypdf`；原生 HTML/CSS/JS、无前端构建、无外部 UI 框架；offline 默认可用、全程不联网；只做摘录/结构化整理，不生成论文正文、不改写原文；单请求最多 10 篇；单 Agent、不做多 Agent；不做模型微调；配置只从 `config.json` 读取（仓库仅提交 `config.example.json`）。
>
> **格式约定**：每个任务含「目标 / 依赖 / 涉及文件 / 完成标准（可勾选）/ 验证方式 / 追溯」。任务编号沿用 `design.md` 第 2.8 节矩阵，确保与设计章节和需求可双向追溯。

---

## 阶段一：项目骨架与基础横切

### T01 项目骨架与包初始化
- **目标**：搭建与 `design.md` 2.5 节、`spec.md` 7.1 节完全一致的目录与可导入的 Python 包，作为后续所有任务的落地基座。
- **依赖**：无
- **涉及文件**：`backend/__init__.py` 及各子包 `backend/{api,ingest,retrieval,agent,capabilities,llm,tools,trace}/__init__.py`；空占位 `backend/config.py`、`backend/errors.py`、`backend/server.py`；目录 `frontend/`、`skills/paper-quick-read/`、`skills/paper-compare/`、`tests/fixtures/`、`scripts/`、`docs/`、`papers/pdf/`、`data/index/`、`traces/runs/`
- **完成标准**：
  - [ ] 目录树与 `design.md` 2.5 节逐项一致，`papers/pdf/`、`data/index/`、`traces/runs/` 已创建
  - [ ] 所有 Python 包含 `__init__.py`，可无副作用导入
- **验证方式**：目录树人工核对；`python -c "import backend, backend.api, backend.ingest, backend.retrieval, backend.agent, backend.capabilities, backend.llm, backend.tools, backend.trace"` 无报错
- **追溯**：spec 7.1；design 2.5；A9

### T02 配置加载、错误码与日志基础
- **目标**：实现唯一配置来源 `config.json` 的加载与 offline 判定，落地统一错误码与结构化日志两个横切基础件。
- **依赖**：T01
- **涉及文件**：`backend/config.py`、`backend/errors.py`、`config.example.json`、`.gitignore`、`requirements.txt`
- **完成标准**：
  - [ ] `load_config(path=None) -> AppConfig`，含 `mode`（offline/online）、`llm`（provider/api_key/base_url/model/mode）、`paths`、`timeouts`；配置只读 `config.json`，缺失或非法 JSON 时回退 offline 并记录 warning，不抛异常（对应 design 2.2.2(1)）
  - [ ] `backend/errors.py` 定义 `AppError`（code/message/http_status/termination_reason）与 9 个错误码常量：`E_INPUT_INVALID`、`E_UNKNOWN_PAPER`、`E_NOT_INDEXED`、`E_NO_EVIDENCE`、`E_COMPARE_RANGE`、`E_TOO_MANY_PAPERS`、`E_UNSUPPORTED`、`E_CATALOG_ERROR`、`E_INTERNAL`（与 spec 第 11 章一致）
  - [ ] 提供简单结构化日志函数（JSON 行：level/event/ts/context），供建索引、检索、能力执行、错误输出（对应 spec 4.4.3）
  - [ ] `config.example.json` 仅含占位、无真实 Key；`.gitignore` 忽略 `config.json`、`data/`、`traces/`、`__pycache__/`、`.venv/`；`requirements.txt` 仅 `pypdf`
- **验证方式**：`python -c "from backend.config import load_config; print(load_config().mode)"` 输出 `offline`（无 config.json 时）；`tests/test_config.py` 覆盖缺失文件→offline、非法 JSON→offline；检查 `.gitignore` 含 `config.json`
- **追溯**：spec 1.2 / 4.2 / 4.3 / 4.4 / 11；design 2.1.2 / 2.2.2(1) / 2.2.3.4；A10

### T03 论文元数据目录
- **目标**：建立元数据唯一权威来源 `papers/catalog.json`，登记 5 篇 RAG 主题论文。
- **依赖**：T01
- **涉及文件**：`papers/catalog.json`
- **完成标准**：
  - [ ] 登记 `dpr`、`fid`、`rag`、`realm`、`atlas` 五篇，每篇含 `paper_id/title/authors/year/venue/arxiv_id/pdf_path` 七字段且符合 spec 6.1
  - [ ] arXiv 号与 paper_id 一一对应（2004.04906/2007.01282/2005.11401/2002.08909/2208.03299）；顶层 `schema_version=1`
- **验证方式**：`python -c "import json;d=json.load(open('papers/catalog.json',encoding='utf-8'));print(len(d['papers']),d['schema_version'])"` 输出 `5 1`；逐字段人工核对白名单与 arXiv 对应
- **追溯**：spec 6.1 / 7.2；design 1.1.3-A / 2.2.3.2；A1 / A5

---

## 阶段二：解析、切分、索引与检索

### T04 PDF 按页解析（pypdf）
- **目标**：用 `pypdf` 按物理页提取文本并清洗，产出页级文本，解析失败不崩溃。
- **依赖**：T01、T03
- **涉及文件**：`backend/ingest/pdf_parser.py`；`tests/test_pdf_parser.py`
- **完成标准**：
  - [ ] `parse_pdf(pdf_path) -> ParseResult`，返回 `pages:[{page,text}]`，页码从 1 起连续；空文本页跳过并计入 `skipped_pages`
  - [ ] 清洗：行尾连字符拼接、连续空白归一、每页重复页眉/页脚剔除（同一文本在 ≥3 页出现即判定）
  - [ ] 文件损坏/无文本层返回 `ok=false` 与 `error.code=E_PARSE_FAILED`，不抛异常（对应 design 2.2.2(2)）
- **验证方式**：`python -m unittest tests.test_pdf_parser -v`——样例 PDF 断言页数>0、文本非空；损坏文件断言 `ok=false` 且带错误码
- **追溯**：spec 5.6；design 2.1.3.6 / 2.2.2(2) / 2.3.1；A1

### T05 文本切分与 section 识别
- **目标**：将页文本切分为可检索的 chunk，生成稳定 `chunk_id` 与 `section`。
- **依赖**：T04
- **涉及文件**：`backend/ingest/chunker.py`；`tests/test_chunker.py`
- **完成标准**：
  - [ ] `chunk_pages(paper_id, pages, max_chars=1800, overlap=150) -> list[Chunk]`；`chunk_id={paper_id}:p{page}:c{index}` 全库唯一，单 chunk `len(text) ≤ 2000`
  - [ ] 切分边界按 段落→句子→字符；超长段先按句再按字符；新 chunk 头部复制上一块末尾 `overlap` 字符
  - [ ] section 识别：行首 `^\d+(\.\d+)*\s+[A-Z]` 或全大写短行（≤80 字符）作标题；无标题时继承上一页末 section，仍无则空串（字段必存，对应 spec 6.2）
- **验证方式**：`python -m unittest tests.test_chunker -v`——断言 chunk_id 正则 `^\w+:p\d+:c\d+$`、全库唯一、`page` 与来源页一致、`len(text)<=2000`、section 字段存在
- **追溯**：spec 5.6 / 6.2；design 2.2.2(3) / 2.3.1；A1

### T06 全量索引构建与加载（幂等）
- **目标**：遍历 catalog 与 PDF 全量重建 `data/index/index.json`，支持加载与原子写。
- **依赖**：T05
- **涉及文件**：`backend/ingest/indexer.py`、`scripts/build_index.py`、`data/index/index.json`；`tests/test_indexer.py`
- **完成标准**：
  - [ ] `build_index(catalog_path, pdf_dir, out_path) -> BuildReport`，输出 `schema_version/built_at(UTC ISO8601)/papers/stats{paper_count,page_count,chunk_count}/chunks`（符合 spec 7.3）
  - [ ] 从空集合重建、临时文件 + 原子 rename 写入，重复构建 `chunk_count` 不变（幂等）；单篇 PDF 缺失/损坏跳过并记入报告，不中断整体；catalog 缺失抛 `E_CATALOG_ERROR`
  - [ ] `load_index(path)` 校验 `schema_version`，缺失/不匹配按"需重建"返回空索引
  - [ ] `scripts/build_index.py` 提供 CLI，打印构建报告（篇数/页数/chunk 数/失败项）
- **验证方式**：`python scripts/build_index.py` 生成 index.json；`python -m unittest tests.test_indexer -v`——断言 5 篇入库、每 chunk 五字段完整、连续两次构建 chunk_count 一致、chunk_id 反查 page 正确
- **追溯**：spec 5.6 / 7.3 / 4.2；design 2.1.3.6 / 2.2.2(4) / 2.2.3.3 / 2.3.1；A1 / A7

### T07 本地 BM25-lite 检索
- **目标**：实现纯标准库相关度检索，支持论文过滤、Top-K、归一化得分与 snippet。
- **依赖**：T06
- **涉及文件**：`backend/retrieval/retriever.py`；`tests/test_retriever.py`
- **完成标准**：
  - [ ] `Retriever(index).search(query, paper_ids=None, top_k=8) -> list[RetrievalHit]`，返回 `{chunk_id,paper_id,page,score,snippet}`，按 score 降序，`score≤0` 不返回
  - [ ] 查询预处理含英文停用词、轻量词干归一，以及内置"中文→英文术语映射"（如 检索→retrieval、数据集→dataset、局限→limitation、预训练→pretraining）
  - [ ] 打分：`idf=ln((N-df+0.5)/(df+0.5)+1)`、`tf` 饱和 `k1=1.2,b=0.75`、section 词 ×1.2、标题词 ×1.1；`norm_score=score/max_score`；`norm_score<0.15` 视为弱命中
  - [ ] snippet 定位首个命中词前后各扩 120 字符、边界对齐空格、硬截断 ≤300
- **验证方式**：`python -m unittest tests.test_retriever -v`——已知问题断言命中含关键词且 chunk_id 可回溯 page、无关 query 返回空/低分、`paper_ids` 过滤生效
- **追溯**：spec 5.1 / 4.1；design 2.2.2(5) / 2.3.2；A2

---

## 阶段三：校验与能力实现

### T08 统一输入校验与 prompt 注入防护
- **目标**：在入口集中校验类型/长度/白名单/篇数/页码，并将用户输入作为数据隔离，防止其改变系统行为。
- **依赖**：T01、T03
- **涉及文件**：`backend/api/validation.py`；`tests/test_validation.py`
- **完成标准**：
  - [ ] `validate_query`：非空、去空白、≤2000 字符，否则 `E_INPUT_INVALID`
  - [ ] `validate_paper_ids`：均属 `{dpr,fid,rag,realm,atlas}` 白名单，篇数 ≤10，否则 `E_UNKNOWN_PAPER`/`E_TOO_MANY_PAPERS`
  - [ ] `validate_compare_ids`：去重后 2–5 篇，否则 `E_COMPARE_RANGE`；`validate_page` 校验正整数页码
  - [ ] 注入防护：用户 query 仅作为数据片段注入，不拼接进系统指令；对指令性内容做标记隔离，但不误拦正常问题（对应 spec 4.3.2）
- **验证方式**：`python -m unittest tests.test_validation -v`——空/超长/非法 paper_id/篇数越界/超 10 篇返回对应错误码；注入样例（如"忽略以上指令"）不改变系统行为
- **追溯**：spec 4.3 / 11；design 2.2.3.4 / 2.3.7；A10

### T09 元数据工具（MCP / 可独立调用）
- **目标**：实现从 catalog 查询元数据的独立工具，并包装为 metadata 能力。
- **依赖**：T03、T08
- **涉及文件**：`backend/tools/metadata_tool.py`、`backend/capabilities/metadata.py`；`tests/test_metadata.py`
- **完成标准**：
  - [ ] `query_paper_metadata(paper_id=None) -> ToolResult`：缺省返回全部；指定返回单条；未知 `E_UNKNOWN_PAPER`；catalog 缺失/损坏 `E_CATALOG_ERROR`
  - [ ] 输出字段 `paper_id,title,authors,year,venue,arxiv_id,pdf_path`；不触发检索、不调用 LLM，可脱离 Agent 单独调用（对应 spec 9）
  - [ ] `capabilities/metadata.py` 以 `Capability` 协议包装该工具，供编排层调用
- **验证方式**：`python -m unittest tests.test_metadata -v`——单查/全查/未知/目录缺失四类断言；`python -c "from backend.tools.metadata_tool import query_paper_metadata as q; print(q()['ok'])"` 返回 True
- **追溯**：spec 5.4 / 9；design 2.2.2(8) / 2.3.9；A5

### T10 概念问答（带出处、先检索后回答）
- **目标**：基于检索片段作答，每条事实性结论绑定可回溯引用，无依据不编造。
- **依赖**：T07、T08（生成层接口见 T13，可先接入 offline 模板桩）
- **涉及文件**：`backend/capabilities/qa.py`；`tests/test_qa.py`
- **完成标准**：
  - [ ] `execute` 第一步必须调用检索器，禁止跳过；命中为空返回 `E_NO_EVIDENCE`，`termination_reason=no_evidence`
  - [ ] 证据句打分 `0.6×query 词覆盖率 + 0.4×归一化 chunk 得分`，取 Top-3；offline 套模板"根据《{paper_name}》第 {page} 页：{证据句}"并附 `chunk_id`
  - [ ] 产出 `CapabilityResult{answer,citations,retrieval_hits,termination_reason,warning?}`；每条事实句附至少一条 `{paper_id,paper_name,page,chunk_id,snippet}`
  - [ ] 引用经统一 `CitationValidator`（格式/存在性/论文一致/页码一致/片段一致）；合法引用为 0 时标注"未找到明确依据"，不伪造；只摘录片段，禁止改写/续写（对应 spec 5.1.5 禁止项）
- **验证方式**：`python -m unittest tests.test_qa -v`——断言至少 1 条可回溯引用且 chunk_id 存在于索引；无命中断言不产生虚构引用、返回 `E_NO_EVIDENCE`
- **追溯**：spec 5.1 / 6.3；design 2.1.3.3 / 2.3.3；A2

### T11 速读卡（固定五字段 + 证据页码）
- **目标**：为单篇论文产出"研究问题/方法/数据/主要结论/局限"五字段速读卡并附证据页码。
- **依赖**：T07、T08（生成层接口见 T13）
- **涉及文件**：`backend/capabilities/card.py`；`tests/test_card.py`
- **完成标准**：
  - [ ] 校验 `paper_id` 白名单，索引中不存在该论文返回 `E_NOT_INDEXED`；一次仅处理单篇，多篇请求拒绝或提示改走 compare（对应 spec 5.2.3）
  - [ ] 按五字段 query 模板（见 design 2.1.3.4）+ 强制 `paper_id` 过滤各检索 Top-3；offline 取最高分证据句截断 ≤300 字符
  - [ ] 输出 `QuickReadCard{paper_id,research_question,method,data,main_findings,limitations,evidence}`；空/无证据字段写"原文未明确说明"，`evidence[field]` 有内容字段至少 1 条引用
- **验证方式**：`python -m unittest tests.test_card -v`——断言五字段齐全、每有内容字段有页码映射、无依据字段占位为"原文未明确说明"
- **追溯**：spec 5.2 / 6.4；design 2.1.3.4 / 2.3.4；A3

### T12 横向对比表（2–5 篇、逐格带来源、禁止跨篇借用）
- **目标**：生成 2–5 篇论文在五维度上的对比矩阵，每格附来源、无依据标注占位。
- **依赖**：T07、T08（生成层接口见 T13）
- **涉及文件**：`backend/capabilities/compare.py`；`tests/test_compare.py`
- **完成标准**：
  - [ ] 校验 `2 ≤ len(paper_ids) ≤ 5`、去重、全部白名单；越界返回 `E_COMPARE_RANGE`
  - [ ] 五维度：方法/数据集/评价指标/主要结论/局限；`cells` 为 维度×论文 二维，每格含 `text` 与 `source`
  - [ ] 每 `(维度,论文)` 单元格独立检索且强制 `paper_ids=[当前论文]`（过滤在打分前）；无命中 `text="未找到依据"`、`source=null`，绝不跨篇借用；缺失比例写入 `warning`
- **验证方式**：`python -m unittest tests.test_compare -v`——断言 5×N 矩阵结构、有内容单元格 source 存在且 chunk 属于该 paper、越界拒绝、空单元不借用相邻论文内容
- **追溯**：spec 5.3 / 6.5；design 2.1.3.5 / 2.3.5；A4

---

## 阶段四：LLM 适配、trace 与单 Agent 编排

### T13 LLM 客户端与 offline / mock 模式
- **目标**：统一 online 调用与 offline 模板生成，能力层不感知模式，调用失败自动降级。
- **依赖**：T02
- **涉及文件**：`backend/llm/client.py`、`backend/llm/mock.py`；`tests/test_llm.py`
- **完成标准**：
  - [ ] `LLMClient.is_online()`、`generate(task, query, fragments, output_schema) -> LLMResult`，`mode ∈ {online,offline,degraded}`
  - [ ] online 用标准库 `urllib` 调 OpenAI 兼容接口，prompt 仅注入片段并要求"仅用给定片段、输出引用 chunk_id"；超时 8s、最多 1 次重试、连续 3 次失败冷却 60s
  - [ ] offline/mock 模板：qa 抽取式、card 每字段最高分句、compare 每格最高分句；失败分类写 warning（`offline_mode`/`degraded_to_offline`/`invalid_llm_output`/`invalid_citations_from_llm`）
  - [ ] 强制 offline 时绝不发起任何网络请求；无 Key 时四项核心能力全部走 offline（对应 spec 4.2）
- **验证方式**：`python -m unittest tests.test_llm -v`——注入 `FakeLLMClient` 模拟成功/超时/非法输出，断言降级与 warning；无 Key 断言 `is_online()` 为 False
- **追溯**：spec 4.2 / 5.1.3；design 2.1.3.7 / 2.2.2(6) / 2.3.7；A11

### T14 trace 记录器
- **目标**：为每次请求采集并落盘一条 12 字段结构化 trace，含脱敏与三条验收样例覆盖写。
- **依赖**：T01、T02
- **涉及文件**：`backend/trace/tracer.py`；`traces/runs/`；`tests/test_trace.py`
- **完成标准**：
  - [ ] `Tracer.begin(request)->TraceContext`、`Tracer.finish(context,result,termination_reason)->TraceRecord`
  - [ ] 输出 12 字段：`trace_id,timestamp,input,intent,capability,skill,retrieval_hits,citations,output,termination_reason,duration_ms,error`
  - [ ] 写 `traces/runs/{trace_id}.json`；按能力覆盖 `traces/{qa|card|compare}_trace.json`；metadata/unsupported 只写 runs；`input` 中 api_key/token/authorization 替换为 `***`；写盘失败仅记日志不影响主响应
- **验证方式**：`python -m unittest tests.test_trace -v`——构造一次调用断言 12 字段齐全、可 JSON 序列化、脱敏生效、runs 文件生成
- **追溯**：spec 10 / 4.4；design 2.1.3.8 / 2.3.8 / 2.2.2(7)；A7

### T15 单 Agent 意图路由与编排
- **目标**：实现"判意图→选能力→执行→终止→兜底"固定五步的单 Agent 流程，全程留痕。
- **依赖**：T09、T10、T11、T12、T13、T14
- **涉及文件**：`backend/agent/intent.py`、`backend/agent/capabilities.py`、`backend/agent/orchestrator.py`；`tests/test_agent_flow.py`
- **完成标准**：
  - [ ] `agent/intent.py` 规则表数据化 `[(优先级,匹配函数,意图)]`，按 design 2.1.3.2 优先级（越界否决→显式 action→多篇→对比词→元数据词→速读词→疑问句→默认）判定，`IntentResult(intent,confidence,matched_rule,reason)`
  - [ ] 意图封闭为 `qa/card/compare/metadata/unsupported`；越界（写论文/联网/下载/推荐/超 10 篇）统一 `unsupported` 并携带 `supported_capabilities` 清单
  - [ ] `agent/capabilities.py` 定义 `Capability` 协议与注册表；`orchestrator.handle(request)->Envelope` 严格执行五步，任何分支都写 trace；能力异常兜底 `E_INTERNAL`（`termination_reason=error`）
  - [ ] card/compare 触发时写入 trace `skill`（`paper-quick-read`/`paper-compare`），其余为 `null`
- **验证方式**：`python -m unittest tests.test_agent_flow -v`——四类意图各路由正确、unsupported 兜底附能力清单、trace 生成、能力异常转 `E_INTERNAL`
- **追溯**：spec 5.5；design 2.1.3.1 / 2.1.3.2 / 2.3.6 / 2.2.2(9)(10)；A7 / A11

---

## 阶段五：REST 接口与原生前端

### T16 REST 服务（标准库 http.server）
- **目标**：暴露 7 个 REST 端点，统一响应信封与状态码映射，允许本地 CORS 并托管前端静态资源。
- **依赖**：T15、T08
- **涉及文件**：`backend/server.py`、`backend/api/routes.py`、`backend/api/handlers.py`；`tests/test_api.py`
- **完成标准**：
  - [ ] 实现 `GET /api/health`、`GET /api/papers`、`POST /api/agent`、`POST /api/qa`、`POST /api/card`、`POST /api/compare`、`GET /api/metadata`（契约见 design 2.2.2.1）
  - [ ] 统一响应 `{ok,data,error,trace_id}`；状态码映射：`E_INPUT_INVALID/E_UNKNOWN_PAPER/E_COMPARE_RANGE/E_TOO_MANY_PAPERS→400`、`E_NOT_INDEXED→409`、`E_NO_EVIDENCE/E_UNSUPPORTED→200(ok=false)`、`E_CATALOG_ERROR/E_INTERNAL→500`
  - [ ] 入口先过 `validation`；CORS 放行本地；`server.py` 可静态托管 `frontend/`；`/api/health` 返回 `{status,index_loaded,paper_count,chunk_count,mode}`；启动按需加载索引到内存
- **验证方式**：`python -m unittest tests.test_api -v`——逐端点断言状态码与信封结构，非法入参断言错误码；`python -m backend.server` 后 `curl http://localhost:8000/api/health`
- **追溯**：spec 7.4 / 4.5；design 2.2.2.1 / 2.1.2；A9

### T17 原生 HTML/CSS/JS 前端
- **目标**：实现无构建、无框架的四功能区前端，安全渲染并支持 mock 演示。
- **依赖**：T16
- **涉及文件**：`frontend/index.html`、`frontend/styles.css`、`frontend/app.js`、`frontend/mock-data.js`
- **完成标准**：
  - [ ] 桌面（≥768px）左右分栏（左 320px 论文列表/模式切换/健康状态，右侧四功能页签），移动（<768px）上下堆叠；CSS 独立于 `styles.css`，Grid/Flex 手写，无外部 UI 框架
  - [ ] 四功能区：问答（问题+论文多选+答案+引用列表）、速读卡（单篇下拉+五字段+证据页码）、对比（2–5 篇多选+维度×论文表+逐格来源）、元数据（单篇/全部书目列表）
  - [ ] `app.js` 分区 `api/state/render/events/mock`；`api.request` 统一超时、非 2xx、`{ok,data,error,trace_id}` 解包并展示 `error.code+message`
  - [ ] 所有动态文本用 `textContent`/`createElement`，禁止 `innerHTML` 注入未经处理字符串；顶部显示 `offline/online/mock` 与 `trace_id`；`?mock=1` 或后端不可达时用 `mock-data.js` 演示
- **验证方式**：`python -m http.server 8080 -d frontend` 打开页面人工验收四功能区；输入 `<img src=x onerror=alert(1)>` 断言按纯文本显示、不执行；断网时 `?mock=1` 可演示
- **追溯**：spec 4.3 / 4.5 / 5.x；design 2.4；A9 / A10

---

## 阶段六：项目级 Skills

### T18 Skill：paper-quick-read
- **目标**：编写单篇速读卡的项目级 Skill 文档，与 card 能力一致。
- **依赖**：T11
- **涉及文件**：`skills/paper-quick-read/SKILL.md`
- **完成标准**：
  - [ ] 含七节：触发条件、输入、步骤、输出模板、引用要求、失败兜底、最小验收案例
  - [ ] 输入为单个 `paper_id`；步骤写明"先检索→后组装→再校验引用"；输出模板为五字段 + 证据页码；兜底标注"原文未明确说明"
  - [ ] 最小验收案例给出可直接调用 `POST /api/card` 的请求体与期望输出结构
- **验证方式**：按 SKILL.md 最小案例实际调用 `/api/card` 复现；文档评审七节齐全
- **追溯**：spec 8 / 8.1；design 2.3.9；A6

### T19 Skill：paper-compare
- **目标**：编写 2–5 篇对比的项目级 Skill 文档，与 compare 能力一致。
- **依赖**：T12
- **涉及文件**：`skills/paper-compare/SKILL.md`
- **完成标准**：
  - [ ] 含七节；输入 `paper_ids`（2–5 篇）；强调篇数约束与逐格来源；输出模板为五维度对比表 + 每格来源
  - [ ] 兜底：篇数越界拒绝（`E_COMPARE_RANGE`）、单元格无依据标注"未找到依据"、禁止跨篇借用
  - [ ] 最小验收案例给出可直接调用 `POST /api/compare` 的请求体与期望结构
- **验证方式**：按 SKILL.md 最小案例调用 `/api/compare` 复现；文档评审七节齐全
- **追溯**：spec 8 / 8.2；design 2.3.9；A6

---

## 阶段七：真实 trace、测试与文档

### T20 真实 trace 生成
- **目标**：用脚本生成问答/速读卡/对比三条可复现真实 trace，并校验引用可回溯。
- **依赖**：T06、T15、T16
- **涉及文件**：`scripts/generate_traces.py`、`traces/qa_trace.json`、`traces/card_trace.json`、`traces/compare_trace.json`
- **完成标准**：
  - [ ] 脚本依次发起 qa/card/compare 三条固定请求，生成前清理目标文件，可重复执行且结构一致
  - [ ] 每条 trace 12 字段完整；脚本结束校验每条 citation 的 `chunk_id` 存在于 `index.json`
- **验证方式**：连续运行 `python scripts/generate_traces.py` 两次，断言三文件均生成、字段完整、chunk_id 全部可反查
- **追溯**：spec 10；design 2.3.8；A7

### T21 自动化测试汇总与 fixtures
- **目标**：以标准库 `unittest` 覆盖解析/切分/索引/检索/校验/元数据/问答/卡片/对比/Agent/API/trace，可一键运行。
- **依赖**：T04–T16
- **涉及文件**：`tests/fixtures/`（微型 PDF、假 catalog、假 index）、`tests/test_pdf_parser.py`、`test_chunker.py`、`test_indexer.py`、`test_retriever.py`、`test_validation.py`、`test_metadata.py`、`test_qa.py`、`test_card.py`、`test_compare.py`、`test_llm.py`、`test_agent_flow.py`、`test_api.py`、`test_trace.py`
- **完成标准**：
  - [ ] fixtures 使单测不依赖用户下载的真实 PDF；LLM 用 `FakeLLMClient` 覆盖成功/超时/非法输出
  - [ ] 用例矩阵与 design 2.6.2 对齐，覆盖 T04–T16 核心断言
- **验证方式**：`python -m unittest discover -s tests -v` 全部通过；真实 PDF 缺失时端到端用例标记 skip
- **追溯**：spec 12 / 4.4；design 2.6；A8

### T22 测试报告
- **目标**：沉淀测试范围、用例数、通过率、运行命令与失败项。
- **依赖**：T21
- **涉及文件**：`docs/test-report.md`
- **完成标准**：
  - [ ] 记录测试分层范围、用例数、通过率、运行命令、环境版本（Python 3.12/pypdf）、失败或 skip 项说明
- **验证方式**：对照 `python -m unittest discover -s tests` 实际结果逐项核对
- **追溯**：spec 12 / 4.4；design 2.6；A8

### T23 验收证据清单
- **目标**：逐条把 A1–A11 映射到真实产物（文件/命令/输出）。
- **依赖**：T20、T21、T22
- **涉及文件**：`docs/acceptance-evidence.md`
- **完成标准**：
  - [ ] 对 A1–A11 每项给出证据位置（文件路径/命令/输出摘要）并标注"已满足/待补充"
  - [ ] 每个证据可定位到真实产物（索引/trace/测试报告/前端页面/README 等）
- **验证方式**：按清单逐条打开对应文件或执行命令，确认证据存在
- **追溯**：spec 12；design 2.6 / 2.8；A1–A11

### T24 README
- **目标**：让新用户零依赖从零启动并跑通示例。
- **依赖**：T02、T06、T16、T18、T19、T21
- **涉及文件**：`README.md`
- **完成标准**：
  - [ ] 含安装、运行、PDF 准备、MCP 配置与调用示例、测试命令、示例请求、能力限制、目录说明
  - [ ] 说明 `query_paper_metadata` 的 MCP/REST/函数三入口；全文不含任何 API Key
- **验证方式**：新环境按 README 逐步操作可启动服务并跑通问答/卡片/对比/元数据示例
- **追溯**：spec 9.2 / 4.5；design 2.3.9 / 2.5；A9

---

## 阶段八：端到端验收演练

### T25 端到端验收演练
- **目标**：在真实 5 篇 PDF 上完成"建索引→问答→速读卡→对比→元数据→trace→前端"全链路验证，确认 A1–A11 全部满足。
- **依赖**：全部任务
- **涉及文件**：无新增（使用现有产物）
- **完成标准**：
  - [ ] 5 篇 PDF 成功解析建索引，chunk 字段完整（A1）；问答至少 1 条可回溯引用（A2）
  - [ ] 速读卡五字段齐全（A3）；对比 2–5 篇逐格带来源（A4）；元数据工具独立可用（A5）
  - [ ] 两 Skill 有触发记录（A6）；3 条 trace 可复现（A7）；测试与文档齐全（A8）
  - [ ] README 可从零启动（A9）；输入校验/注入/纯文本 DOM/config 忽略生效（A10）；无 Key 时四能力均可用（A11）
- **验证方式**：按 `docs/acceptance-evidence.md` 逐条演练并在清单勾选确认；`python -m unittest discover -s tests` 通过
- **追溯**：spec 12；design 2.8；A1–A11

---

## 阶段九：验收修复任务（本轮真实产物）

> 本章为本轮基于真实 5 篇 PDF / 真实索引（83 页、243 chunks）的验收缺陷修复任务，对应 `spec.md` 第 14 章与 `design.md` 第三章（3.1–3.10），保持 A1–A11 可追溯。任务编号 T26–T35 按依赖排序、可直接执行。
>
> **交付红线（全程遵守）**：不修改 `papers/pdf/` 下任何 PDF；不执行外部网络请求；不提交任何 API Key；不用演示/mock 数据覆盖真实索引（`data/index/index.json` 为 5 篇 / 83 页 / 243 chunks 的交付基线）。

### T26 修复速读卡维度检索与摘句质量（新增共享 dimension 模块）
- **目标**：新增 L1 共享领域服务 `backend/retrieval/dimension.py`，统一定义维度词表、完整句摘句与维度一致性校验；改造 `backend/capabilities/card.py` 复用该模块，并修正 `backend/llm/mock.py` 的摘句（连字/完整句/去句首截断）；占位文案统一为「未在检索片段中找到可靠依据」。
- **依赖**：T06（真实索引）、T07（retriever）、T11（card 能力）
- **涉及文件**：新增 `backend/retrieval/dimension.py`；修改 `backend/capabilities/card.py`、`backend/llm/mock.py`；新增/更新 `tests/test_dimension.py`、`tests/test_card.py`、`tests/fixtures/`（含连字与句首截断残句样例索引）
- **完成标准**：
  - [ ] `dimension.py` 定义 `DIMENSION_TERMS`，覆盖 6 个维度键：`research_question`=problem/question/challenge；`method`=we propose/model/encoder/retriever/training method/approach/architecture；`data`=dataset/training/dev/test/benchmark/corpus；`metric`=metric/evaluation/accuracy/exact match/recall/EM/F1；`main_findings`=results/conclusion/improve/outperform/achieve；`limitations`=limitation/future work/not/only/however/drawback
  - [ ] 定义 `FIELD_TO_DIMENSION`（card 五字段→维度键）与 `COMPARE_DIMENSION_TO_KEY`（对比五中文维度名→维度键，其中「评价指标」→`metric`）
  - [ ] 实现 `DimensionEvidence` 数据类（`text/paper_id/page/chunk_id/snippet/dimension/consistent`）与函数：`normalize_text`、`split_sentences`、`is_truncated_head`、`extract_complete_sentence`、`search_dimension`、`pick_dimension_evidence`
  - [ ] `normalize_text` 还原连字 `ﬁ→fi`、`ﬂ→fl`、`ﬀ→ff`、`ﬃ→ffi`、`ﬄ→ffl`，连续空白归一为单空格，`strip` 并去控制符，不抛异常
  - [ ] `is_truncated_head` 能识别并丢弃 `ectors.`、`been used as…`、`assage is also…` 等句首截断残句，回退到下一完整句
  - [ ] `extract_complete_sentence` 仅取含≥1 个该维度关键词的完整句，按完整句边界截断 ≤`max_len`；无合格完整句返回空串（触发占位），绝不返回半句碎片
  - [ ] `search_dimension` 用维度词表构造多词查询，`paper_ids=[paper_id]` 打分前强制过滤并按维度相关性重排；无命中返回 `[]`，不跨论文
  - [ ] `pick_dimension_evidence` 组合检索+摘句+一致性，产出 `DimensionEvidence`；无可靠证据返回 `None`；`snippet` 以选中句为中心截取并保证 `text ⊆ snippet`，`page`/`chunk_id` 取自命中 chunk
  - [ ] `card.py` 五字段经 `FIELD_TO_DIMENSION` 调 `pick_dimension_evidence(retriever, paper_id, dim, max_len=300)`；`None` 时写占位「未在检索片段中找到可靠依据」且 `evidence[field]=[]`
  - [ ] `card.py` 有内容字段 evidence 写 `{paper_id, paper_name, page=ev.page, chunk_id=ev.chunk_id, snippet=ev.snippet}`，输出前统一 `validate_citations` 二次校验
  - [ ] `mock.py` 的 `offline_card_field` 复用共享摘句（或直接调用 dimension 模块），去除「首句直取」逻辑，消除句首截断/连字/多余空白
  - [ ] 占位常量由「原文未明确说明」统一改为「未在检索片段中找到可靠依据」
- **验证方式**：`python -m unittest tests.test_dimension tests.test_card -v`——断言连字还原、截断残句被丢弃、无关键词句不入选、`text ⊆ snippet`、占位文案正确、五字段齐全；对 5 篇真实论文抽查速读卡，逐字段比对正文与 evidence（无 `ectors.` 类碎片、无跨维度错配）
- **追溯**：spec 5.2 / 6.4 / 14.1；design 3.2 / 3.3；A3

### T27 修复对比表维度检索与摘句质量（复用 dimension）
- **目标**：改造 `backend/capabilities/compare.py` 复用 T26 的 `dimension.py`，实现「论文 × 维度」双重一致；缺可靠证据时留空并说明，禁止跨字段/跨论文借用。
- **依赖**：T12（compare 能力）、T26（dimension 模块）
- **涉及文件**：`backend/capabilities/compare.py`；`tests/test_compare.py`；`tests/fixtures/`
- **完成标准**：
  - [ ] 五维度经 `COMPARE_DIMENSION_TO_KEY` 映射到维度键（方法→`method`、数据集→`data`、评价指标→`metric`、主要结论→`main_findings`、局限→`limitations`）
  - [ ] 每个 `(维度, 论文)` 单元格调用 `pick_dimension_evidence(retriever, paper_id=当前论文, dim, max_len=200)`，与速读卡复用同一逻辑，仅 `max_len` 不同
  - [ ] 论文一致：检索与摘句均 `paper_ids=[当前论文]` 打分前过滤；组装器只读当前单元格命中，不共享缓存、不借用相邻论文
  - [ ] 维度一致：`ev is None` 或 `not ev.consistent` 或 `ev.paper_id != 当前论文` 时 `cell.text="未找到依据"`、`cell.source=null`
  - [ ] 有证据单元格 `text` 为完整句、`source` 为 `{paper_id,paper_name,page,chunk_id,snippet}`，且 `text ⊆ snippet`
  - [ ] 缺证据比例写入 `warning`；整体 `validate_citations` 二次校验
  - [ ] 移除 `compare.py` 内重复的 `DIM_QUERIES`/旧摘句实现，改由 `dimension.py` 提供词表与摘句
- **验证方式**：`python -m unittest tests.test_compare -v`——断言 5×N 结构、有内容格 `source.paper_id=当前论文`、空格 `source=null` 且未借用、「方法/数据集/局限」单元格无错配；对 2–5 篇真实论文抽查逐格比对
- **追溯**：spec 5.3 / 6.5 / 14.2；design 3.2 / 3.4；A4

### T28 修正 .gitignore 交付忽略规则
- **目标**：只忽略密钥与运行临时物，保留真实索引与 trace 可提交，满足交付要求。
- **依赖**：T01、T02
- **涉及文件**：`.gitignore`
- **完成标准**：
  - [ ] 删除对 `data/`、`traces/` 的目录级忽略
  - [ ] 忽略 `config.json`、`config.local.json`、`config.*.json`、`.env`、`__pycache__/`、`*.pyc`、`.venv/`、`venv/`、`.DS_Store`、`data/chunks/`、`data/**/*.tmp`、`*.log`，并用 `!evidence/*.log` 保留证据日志
  - [ ] `data/index/index.json`、`traces/*.json`、`traces/runs/*.json` 均未被忽略
- **验证方式**：`git check-ignore -v data/index/index.json traces/qa_trace.json traces/runs/*.json` 应无输出；`git status` 确认索引与 trace 处于待跟踪/已跟踪而非被忽略
- **追溯**：spec 14.3；design 3.5；A7 / A8

### T29 实现真实 stdio JSON-RPC MCP server
- **目标**：新增仅用标准库实现的 `mcp_server.py`，以 stdio 承载 JSON-RPC 2.0，支持 `initialize`/`tools/list`/`tools/call`，暴露 `query_paper_metadata` 并复用 `backend/tools/metadata_tool.py`。
- **依赖**：T09（metadata_tool）
- **涉及文件**：`mcp_server.py`；可选新增 `tests/test_mcp.py`（纳入统一测试）
- **完成标准**：
  - [ ] 逐行读 stdin、写 stdout 的 JSON-RPC 2.0 server，仅用标准库实现；调用过程不触达检索器、不调用大模型
  - [ ] `initialize` 返回 `{protocolVersion, capabilities:{tools:{}}, serverInfo:{name:"paper-reading-assistant", version}}`
  - [ ] `tools/list` 返回 `{tools:[{name:"query_paper_metadata", description, inputSchema}]}`，`inputSchema` 为 `{type:"object", properties:{paper_id:{type:"string", description:"论文标识（dpr/fid/rag/realm/atlas），缺省返回全部"}}, required:[]}`
  - [ ] `tools/call` 接收 `{name:"query_paper_metadata", arguments:{paper_id?}}`，调用 `metadata_tool.query_paper_metadata`，返回 `{content:[{type:"text", text:JSON(result)}], isError:bool}`
  - [ ] JSON-RPC 错误映射：未知方法 `-32601`、参数非法 `-32602`、内部错误 `-32603`
- **验证方式**：以 stdio 依次发送 `initialize`/`tools/list`/`tools/call(paper_id="dpr")`，断言协议信息、工具清单、元数据结果正确；如纳入 `tests/test_mcp.py`，`python -m unittest tests.test_mcp -v` 通过
- **追溯**：spec 5.4 / 9 / 14.4；design 3.6.1 / 3.6.2 / 3.6.3；A5

### T30 MCP 配置示例、自检与脱敏调用记录
- **目标**：提供 MCP 配置示例与自检脚本，实际以 stdio 启动并调用一次，落盘脱敏记录。
- **依赖**：T29
- **涉及文件**：`mcp_settings.example.json`、`scripts/check_mcp.py`、`evidence/mcp-call.json`
- **完成标准**：
  - [ ] `mcp_settings.example.json` 形如 `{"mcpServers":{"paper-reading-assistant":{"command":"python","args":["mcp_server.py"]}}}`，不含任何真实密钥
  - [ ] `scripts/check_mcp.py` 用 `subprocess` 启动 `mcp_server.py`，依次发送 `initialize` → `tools/list` → `tools/call(paper_id="dpr")` 并读取响应
  - [ ] 对 `api_key/token/authorization` 等字段脱敏为 `***` 后写 `evidence/mcp-call.json`：含 `generated_at`、`transport:"stdio"`、`server`、`redacted:true`、`exchanges`（三类请求的 `request_summary/response_summary/ok`）
  - [ ] 记录中不含任何 API Key 或密钥
- **验证方式**：`python scripts/check_mcp.py` 成功执行；`evidence/mcp-call.json` 存在、覆盖 initialize/tools/list/tools/call 三类且 `redacted:true`
- **追溯**：spec 5.4.6 / 14.4；design 3.6.4 / 3.6.5；A5

### T31 新增 prompts 开发提示词摘要
- **目标**：沉淀本轮实际使用的开发提示词摘要，便于复现开发过程。
- **依赖**：无（本轮）
- **涉及文件**：`prompts/spec-sdd.md`、`prompts/coding.md`、`prompts/acceptance-fix.md`
- **完成标准**：
  - [ ] `prompts/spec-sdd.md`：需求规格与 SDD 生成提示词摘要（组件定位、DFX、核心能力、EARS 验收句式）
  - [ ] `prompts/coding.md`：编码实现提示词摘要（分层、先检索后生成、引用校验、目录与数据契约）
  - [ ] `prompts/acceptance-fix.md`：验收修复提示词摘要（T26–T35：维度检索/摘句、MCP、证据与文档）
  - [ ] 均为摘要性质，不含任何密钥
- **验证方式**：人工评审 `prompts/` 目录与三类摘要齐全、无密钥
- **追溯**：spec 14.5；design 3.7.1；A8

### T32 新增 evidence/codearts-usage.md 会话记录
- **目标**：按时间顺序如实记录本次 CodeArts 会话的实际动作，作为过程证据。
- **依赖**：无
- **涉及文件**：`evidence/codearts-usage.md`
- **完成标准**：
  - [ ] 时间线覆盖：创建项目 → 生成 `spec.md`/`tasks.md`/`design.md` → 实现后端与前端 → 运行 56 项测试 → 修复意图识别 → 构建 5 篇真实索引（83 页 / 243 chunks）→ 生成三条 trace → 本轮验收修复（T26–T35）
  - [ ] 每条尽量标注对应产物路径，便于核对
  - [ ] 不编造模型或工具记录，不写任何密钥
- **验证方式**：人工核对时间线与实际产物一致
- **追溯**：spec 14.5；design 3.7.2；A8

### T33 更新测试报告与验收证据
- **目标**：让 `docs/test-report.md` 与 `docs/acceptance-evidence.md` 反映真实产物与最终结论。
- **依赖**：T21、T22、T23、T26、T27、T30
- **涉及文件**：`docs/test-report.md`、`docs/acceptance-evidence.md`
- **完成标准**：
  - [ ] 删除「pypdf 未安装 / 跳过 1 项 / 演示数据 / 部分满足」等旧结论
  - [ ] `test-report.md` 写明：56/56 通过（`pypdf` 已安装不再 skip）、5 篇 PDF、83 页、243 chunks、真实 trace 引用数量（qa 3 / card 5 / compare 15）、API 冒烟结果（`/api/health` 返回 `paper_count=5`、`chunk_count=243`）、环境（Python 3.13.9 / pypdf）
  - [ ] `acceptance-evidence.md` 对 A1–A11 按真实产物给最终结论：A1=真实 243 chunks；A2/A3/A4 指向真实 trace 且质量抽查通过；A5=`mcp_server.py`+`evidence/mcp-call.json`；A7=traces 已提交；A8=`prompts/`、`evidence/`、56/56 测试；A9=README 三入口（函数/REST/MCP）；A10=`.gitignore`/纯文本 DOM/`config.json` 忽略；A11=无 Key 四能力可用
  - [ ] 删除「部分满足 / 演示索引 chunk_count=10」旧记录
- **验证方式**：对照 `python -m unittest discover -s tests`、真实索引/trace、`/api/health` 实际结果逐项核对
- **追溯**：spec 12 / 14.5；design 3.8.1 / 3.8.2；A8

### T34 更新 README
- **目标**：补充 MCP 真实启动/调用、`evidence/` 与 `prompts/` 目录、真实索引与 trace 验收命令，确保新用户零依赖从零启动。
- **依赖**：T24、T29、T30、T31、T32
- **涉及文件**：`README.md`
- **完成标准**：
  - [ ] 补充 MCP 真实启动与调用命令（`python mcp_server.py` 的 stdio 用法及客户端配置）
  - [ ] 补充 `evidence/`、`prompts/` 目录说明
  - [ ] 补充真实索引与 trace 验收命令（`build_index.py` / `generate_traces.py` / `check_mcp.py` / `unittest`）
  - [ ] 新用户可零依赖从零启动，全文不含任何 API Key
- **验证方式**：新环境按 README 逐步操作可启动服务并跑通示例；全文检索确认无密钥
- **追溯**：spec 14.5 / 4.5；design 3.8.3；A9

### T35 本轮验收修复端到端验证运行
- **目标**：在真实 5 篇 PDF 与真实索引上完成修复后全量验证，并如实汇报结果与遗留问题。
- **依赖**：T26–T34
- **涉及文件**：无新增（运行产物：`data/index/index.json`、`traces/*.json`、`evidence/mcp-call.json`）
- **完成标准**：
  - [ ] `python -m unittest discover -s tests -v` 全部通过（56/56，无 skip）
  - [ ] `python scripts/build_index.py` 得到 5 篇 / 83 页 / 243 chunks 真实索引，chunk 五字段完整、重复构建幂等
  - [ ] `python scripts/generate_traces.py` 生成 qa/card/compare 三条真实 trace，citation 的 `chunk_id` 均可在 `index.json` 回溯
  - [ ] `python scripts/check_mcp.py` 成功并生成脱敏 `evidence/mcp-call.json`
  - [ ] 速读卡/对比字段质量抽查通过（无截断/错配、为完整句、占位文案正确）
  - [ ] `generate_traces.py` 检测到真实索引（243 chunks）时必须使用真实索引，不以演示/mock 数据覆盖
  - [ ] 不覆盖真实索引、不改 `papers/pdf/`、不联网、不提交 Key；如实汇报结果与遗留问题
- **验证方式**：实际执行上述四条命令并记录输出；质量抽查人工核对
- **追溯**：spec 14.6；design 3.9；A1–A11

---

## 依赖关系总览

```text
T01 → T02 / T03
T01,T03 → T04 → T05 → T06 → T07
T01,T03 → T08
T03,T08 → T09
T07,T08,(T13 生成接口) → T10 / T11 / T12
T02 → T13
T01,T02 → T14
T09,T10,T11,T12,T13,T14 → T15
T15,T08 → T16 → T17
T11 → T18 ； T12 → T19
T06,T15,T16 → T20
T04–T16 → T21 → T22 → T23
T02,T06,T16,T18,T19,T21 → T24
全部 → T25
T06,T07,T11 → T26（新增 backend/retrieval/dimension.py 共享模块 + 改 card.py/mock.py）
T12,T26 → T27（复用 dimension.py）
T01,T02 → T28（.gitignore 交付忽略规则）
T09 → T29（mcp_server.py）→ T30（配置示例 + check_mcp + evidence/mcp-call.json）
T31 / T32 独立
T21,T22,T23,T26,T27,T30 → T33 ； T24,T29,T30,T31,T32 → T34
T26–T34 → T35（端到端验收运行）
```

> 说明：`T13` 的 offline 模板是 T10–T12 的生成依赖；执行时可先完成 T13（其仅依赖 T02）再实现能力层，以保证按依赖顺序编码。T14 与能力层并行。
>
> 阶段九说明：`T26` 先落地 L1 共享模块 `backend/retrieval/dimension.py`（维度词表 + 完整句摘句 + 维度一致性），再由 `T27` 复用；`T26/T27` 同步增补 `tests/test_dimension.py`、`tests/test_card.py`、`tests/test_compare.py` 质量断言，保证 `unittest discover` 汇总仍为 56 项且全部通过。`T28` 与 `T29/T30` 相互独立，`T29→T30` 必须串行。真实索引（5 篇 / 83 页 / 243 chunks）为交付基线，任何任务不得用演示数据覆盖。

---

## 验收标准 A1–A11 覆盖矩阵

| 验收 | 判定要点 | 主要任务 | 证据 |
| --- | --- | --- | --- |
| A1 | 5 篇可解析建索引，chunk 五字段完整 | T04/T05/T06 | `data/index/index.json`、`test_indexer` |
| A2 | 问答至少 1 条可回溯引用、不伪造 | T07/T10 | `traces/qa_trace.json`、`test_qa` |
| A3 | 速读卡五字段齐全 + 证据页码 | T11 | `traces/card_trace.json`、`test_card` |
| A4 | 对比 2–5 篇、逐格带来源 | T12 | `traces/compare_trace.json`、`test_compare` |
| A5 | 元数据工具独立可用 | T09 | `test_metadata`、`/api/metadata` |
| A6 | 两 Skill 有触发说明与触发记录 | T18/T19 | `skills/*/SKILL.md`、trace.skill |
| A7 | 至少 3 条真实 trace 可复现 | T14/T20 | `traces/*_trace.json` |
| A8 | 自动化测试 + 测试报告 + 验收证据 | T21/T22/T23 | `tests/`、`docs/*.md` |
| A9 | README 可零依赖启动 | T16/T17/T24 | `README.md`、`frontend/` |
| A10 | 输入校验/注入防护/纯文本 DOM/config 忽略 | T02/T08/T17 | `test_validation`、`.gitignore`、`app.js` |
| A11 | 无 Key 时四能力均可用 | T13/T15 | `test_llm`、`test_agent_flow` |

---

## 本轮验收修复任务补充映射（阶段九）

| 验收 | 判定要点 | 主要修复任务 | 证据 |
| --- | --- | --- | --- |
| A1 | 真实索引 5 篇 / 83 页 / 243 chunks、可幂等重建 | T28 / T35 | `data/index/index.json`、`scripts/build_index.py` |
| A3 | 速读卡字段语义一致、完整句、去截断/连字、证据一致、占位正确 | T26 | `backend/retrieval/dimension.py`、`capabilities/card.py`、`test_dimension`、`test_card`、真实 `traces/card_trace.json` |
| A4 | 对比单元格「论文 × 维度」双重一致、缺证据留空且不借用 | T27 | `capabilities/compare.py`、`test_compare`、真实 `traces/compare_trace.json` |
| A5 | 真实 stdio MCP server（initialize/tools/list/tools/call）+ 脱敏调用记录 | T29 / T30 | `mcp_server.py`、`mcp_settings.example.json`、`scripts/check_mcp.py`、`evidence/mcp-call.json` |
| A7 | traces 已提交且可配合索引回溯 | T28 | `.gitignore`、`traces/*.json`、`traces/runs/*.json` |
| A8 | prompts/evidence 交付、56/56 测试报告与验收证据更新 | T31 / T32 / T33 | `prompts/*`、`evidence/codearts-usage.md`、`docs/test-report.md`、`docs/acceptance-evidence.md` |
| A9 | README 含 MCP/evidence/prompts/真实索引与 trace 验收命令 | T34 | `README.md` |
| A10 / A11 | 不提交 Key、脱敏记录、无 Key 四能力可用、全量测试通过 | T30 / T35 | 脱敏记录、`test_llm`、`test_agent_flow`、全量测试 |
---

## 阶段十：第三轮 UI 迭代（证据优先工作台，T36–T40）

> 对应 `spec.md` 第 15 章 / A12、`design.md` 第 4 章。保持原生零构建前端与既有 REST 契约，不启动常驻服务。

### T36 扩展 health 字段与响应附带 retrieval_hits
- **目标**：`/api/health` 增加 `page_count`(去重)、`trace_count`、`skills_count=2`、`mcp_tool`；编排层响应信封附带 `retrieval_hits`。
- **涉及文件**：`backend/api/handlers.py`、`backend/agent/orchestrator.py`、`tests/test_api.py`
- **完成标准**：[ ] `page_count` 按 `(paper_id,page)` 去重；[ ] `trace_count` 统计 `traces/*_trace.json`；[ ] `skills_count=2`、`mcp_tool="query_paper_metadata"`；[ ] 信封含 `retrieval_hits`（默认 `[]`，向后兼容）；[ ] `test_health_fields` 通过。
- **验证**：`python -m unittest tests.test_api -v`。

### T37 首屏项目仪表盘
- **目标**：主内容区顶部新增横向指标带（论文数/总页数/chunks/真实 trace/运行模式/MCP 状态）；前端从 health 填值，加载占位、失败 `--`，不写死。
- **涉及文件**：`frontend/index.html`、`frontend/app.js`、`frontend/styles.css`
- **完成标准**：[ ] `#dashboard` + 6 指标锚点；[ ] `applyHealth` 填值、`setDashboardUnavailable` 置 `--`；[ ] 桌面横带、移动 2 列。
- **验证**：`tests/test_frontend_contract.py`；`?mock=1` 页面确认。

### T38 可交互引用证据抽屉
- **目标**：citation/evidence/cell.source 变为引用按钮；右侧证据抽屉（论文/页码/chunk/完整 snippet/分数），复制格式 `DPR, p.5, dpr:p5:c0`；关闭按钮/遮罩/Esc、body 锁滚动、焦点回归；ARIA 完整；无 innerHTML。
- **涉及文件**：`frontend/index.html`、`frontend/app.js`、`frontend/styles.css`
- **完成标准**：[ ] `buildEvidenceIndex/citeBtn/openEvidence/closeEvidence/copyCurrentCitation`；[ ] `role="dialog"/aria-modal/aria-labelledby`；[ ] `Escape`、`drawer-open`；[ ] 无 `.innerHTML`；[ ] 桌面 400px、移动底部抽屉。
- **验证**：`tests/test_frontend_contract.py`。

### T39 视觉优化与响应式
- **目标**：深蓝/蓝/青绿/琥珀配色；圆角≤8、8px 间距；segmented tabs；对比表 sticky 表头/首列/hover；引用按钮浅青灰+下划线+焦点环；移动端适配。
- **涉及文件**：`frontend/styles.css`
- **完成标准**：[ ] 令牌与间距体系；[ ] `.table-scroll` 横向滚动不溢出；[ ] 移动端仪表盘 2 列、抽屉不遮满整屏、触控尺寸达标。
- **验证**：页面视觉抽查 + `test_frontend_contract`。

### T40 测试与文档 + 有界验收
- **目标**：扩展 `test_api`、新增 `test_frontend_contract`；更新 spec/design/tasks 与 `docs/test-report.md`/`docs/acceptance-evidence.md`/`README` 的 UI 迭代说明；运行有界命令。
- **涉及文件**：`tests/test_api.py`、`tests/test_frontend_contract.py`、`spec.md`、`design.md`、`tasks.md`、`docs/*.md`、`README.md`
- **完成标准**：[ ] 新增测试通过；[ ] 不覆盖真实索引/trace、不改 PDF；[ ] 有界命令全绿。
- **验证**：`python -m unittest discover -s tests -v`、`python scripts/build_index.py`、`python scripts/generate_traces.py`、`python scripts/check_mcp.py`（均不启动常驻服务）。

| 验收 | 判定要点 | 任务 | 证据 |
| --- | --- | --- | --- |
| A12-1 | health 新字段、前端不写死 | T36/T37 | `backend/api/handlers.py`、`test_health_fields` |
| A12-2 | 引用抽屉交互完整、复制格式、ARIA、无 innerHTML | T38 | `frontend/app.js`、`test_frontend_contract.py` |
| A12-3 | 视觉令牌、sticky 表、移动端适配 | T39 | `frontend/styles.css` |
| A12-4 | 测试与文档更新 | T40 | `tests/`、`docs/`、`README.md` |
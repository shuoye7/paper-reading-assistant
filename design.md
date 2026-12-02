# 文献阅读与整理助手 技术设计说明书（design.md）

| 项 | 内容 |
| --- | --- |
| 文档类型 | 技术设计（Design / How） |
| 上游输入 | `spec.md`（需求规格）、`tasks.md`（任务清单） |
| 研究主题 | 检索增强生成（RAG） |
| 目标语料 | DPR、FiD、RAG、REALM、Atlas 五篇 PDF |
| 设计基线 | 空项目（0 源文件），全部能力为新增 |
| 技术栈 | Python 3.12 标准库 + `pypdf`；原生 HTML/CSS/JS；无构建步骤 |
| 追溯方式 | 每节标注 `[spec x.y]` 与 `[TXX]`，第 2.8 节给出完整矩阵 |

> 本文档只描述「如何构建」：分层、模块职责、接口契约、数据结构、算法机制与落地目录；不包含可直接运行的业务代码实现。

---

# 一、需求与存量功能关系分析

## 1.0 项目基线

| 基线项 | 当前现状 | 对设计的影响 |
| --- | --- | --- |
| 代码存量 | 目录内 0 个源文件，无既有模块 | 无历史包袱，按 `spec.md` 7.1 节从零搭建 |
| 依赖存量 | 无第三方框架，仅允许 `pypdf` | 检索、HTTP、JSON、切分全部标准库实现 |
| 运行形态 | 本地单机启动 | 不做鉴权、多租户、公网托管 `[spec 1.4]` |
| 模型依赖 | 可选 OpenAI 兼容 API | offline 为默认可用路径，online 为增强路径 `[spec 4.2]` |
| 数据契约 | `catalog.json`、`index.json`、REST 响应、trace 结构已在 spec 固定 | 视为"准存量契约"，设计不得破坏字段与语义 |

**结论**：`spec.md` 第 5 章的六项核心能力（5.1 问答、5.2 速读卡、5.3 对比、5.4 元数据、5.5 单 Agent、5.6 索引）在存量代码中均无对应实现。因此 1.1.1「已实现」与 1.1.2「需扩展」为空集，设计重心落在 1.1.3「需新增」以及 1.2「必须遵守的既有契约」。

## 1.1 需求功能与存量功能对比

### 1.1.1 已实现功能

| 需求功能 | 存量功能 | 代码位置 | 匹配度 |
| --- | --- | --- | --- |
| 全部 5 大能力 + 索引 + Agent + 接口 + 前端 | 无 | 项目为空，无源文件 | 0% |

说明：空项目不存在可复用实现，匹配度统一记为 0%，不虚构存量能力。

### 1.1.2 需要扩展的功能

| 需求功能 | 存量功能 | 差异说明 | 扩展方向 |
| --- | --- | --- | --- |
| 无 | 无 | 无存量代码可供改造 | 不适用，全部按新增处理 |

### 1.1.3 需要新增的功能或接口

按业务模块分组，每组给出功能点、输入、输出/核心逻辑、依赖、需求编号与任务编号。

**A. 运行骨架与配置**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| 目录骨架与包初始化 | 无 | 创建 `backend/*`、`frontend/`、`skills/`、`tests/` 等可导入包 | 无 | 7.1 | T01 |
| 配置加载 | `config.json`（可缺省） | 解析 LLM 配置；缺省返回 offline 模式 | 文件系统 | 1.2 / 4.2 | T02 |
| 忽略与依赖声明 | 无 | `.gitignore` 屏蔽 `config.json` 等密钥与运行临时物；`requirements.txt` 仅 `pypdf`；但**索引 `data/index/index.json` 与 `traces/*.json`、`traces/runs/*.json` 须保留提交**（验收修复见 3.5 / T28） | 无 | 4.3 / 4.5 / 14.3 | T02/T28 |
| 元数据目录 | 人工整理 | `papers/catalog.json` 登记 5 篇，字段符合 6.1 | 无 | 6.1 / 7.2 | T03 |

**B. 解析、切分、索引、检索**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| PDF 按页解析 | PDF 路径 | `[{page, text}]`，空文本页跳过，损坏文件返回结构化错误 | pypdf | 5.6 | T04 |
| 文本切分 | 页文本 + `paper_id` | `Chunk` 列表，`chunk_id={paper_id}:p{page}:c{index}`，单块 ≤2000 字符 | T04 | 5.6 / 6.2 | T05 |
| 全量索引构建 | catalog + PDF 目录 | `index.json`（schema/built_at/papers/stats/chunks），幂等覆盖 | T05 | 5.6 / 7.3 | T06 |
| 本地检索 | query、可选 `paper_ids`、Top-K | 按相关度排序的 `RetrievalHit`，含 score 与 snippet | T06 | 5.1 | T07 |

**C. 校验与能力层**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| 统一输入校验 | 原始请求体 / 查询参数 | 类型、长度、白名单、篇数、页码范围校验；注入内容隔离 | T01/T03 | 4.3 / 11 | T08 |
| 元数据工具 | `paper_id?` | 从 catalog 单查或全查，可独立调用 | T03/T08 | 5.4 / 9 | T09 |
| 概念问答 | query、`paper_ids?` | 先检索后作答，逐结论绑定 `Citation`，无依据返回 `E_NO_EVIDENCE` | T07/T08 | 5.1 | T10 |
| 速读卡 | `paper_id` | 五字段 + `evidence`，无依据字段占位 | T07/T08 | 5.2 / 6.4 | T11 |
| 横向对比 | `paper_ids`(2–5) | 5 维 × N 篇矩阵，逐格 `source`，空单元标注 | T07/T08 | 5.3 / 6.5 | T12 |

**D. Agent、LLM 与 trace**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| LLM 客户端 | 配置、prompt、片段 | online 调用；无 Key 走 mock；失败降级 | T02 | 4.2 / 5.1.3 | T13 |
| trace 记录器 | 请求上下文 | 完整 12 字段 trace，写入 `traces/` | T01 | 10 | T14 |
| 单 Agent 编排 | 任意请求 | 判意图→选能力→执行→终止→兜底，全程留痕 | T09–T14 | 5.5 | T15 |

**E. 对外接口与前端**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| REST 服务 | HTTP 请求 | 7 个端点，统一 `{ok,data,error,trace_id}`，CORS 本地放行 | T15/T08 | 7.4 | T16 |
| 前端四功能区 | 用户操作 | 问答/速读卡/对比/元数据，引用展示，纯文本渲染 | T16 | 4.3 / 5.x | T17 |

**F. Skills、MCP、trace、测试与文档**

| 功能点 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- |
| Skill：paper-quick-read | `paper_id` | 七段式 `SKILL.md`，产出五字段卡片 | T11 | 8.1 | T18 |
| Skill：paper-compare | `paper_ids`(2–5) | 七段式 `SKILL.md`，产出对比表 | T12 | 8.2 | T19 |
| MCP 元数据工具暴露 | `query_paper_metadata` | 内部函数 + `/api/metadata` + MCP 注册说明 | T09 | 9 | T09/T16/T24 |
| 真实 trace 生成 | 脚本调用 | 3 条可复现 trace（qa/card/compare） | T06/T15/T16 | 10 | T20 |
| 自动化测试与文档 | 测试用例 | 覆盖 T04–T16，输出测试报告与验收证据 | 全部 | 12 | T21–T24 |

## 1.2 既有契约与约束分析

项目无存量代码，但存在六类必须在设计中兑现的"准存量契约"。它们是后续演进与验收的硬约束。

| 契约 | 关键约束点 | 设计要求 |
| --- | --- | --- |
| 目录契约 `[spec 7.1]` | 文件位置固定，前端无构建 | 所有模块路径与 7.1 一致；`frontend/` 可直接静态托管 |
| `catalog.json` `[spec 6.1/7.2]` | 7 字段必填，`paper_id` 白名单 5 个 | 校验层以 catalog 为唯一权威来源，禁止硬编码多份论文表 |
| `index.json` `[spec 7.3]` | schema_version/papers/stats/chunks；chunk 5 字段 | 写入前整体重建，禁止增量累加；读取时校验 schema_version |
| REST 响应 `[spec 7.4]` | `{ok,data,error,trace_id}` | 成功/失败共用信封；错误码与 11 章对齐 |
| trace `[spec 10]` | 12 字段固定，引用可回溯 | 每个请求恰好一条；引用必须能在 index 中反查命中 |
| 错误码 `[spec 11]` | 9 个错误码语义固定 | 异常在能力层映射为业务错误，接口层只做序列化，不重新发明错误码 |

约束补充：

1. **无 Key 可用性**：任何能力不得把"调用大模型"作为前置条件 `[spec 4.2]`。
2. **引用真实性**：引用必须来自实际 chunk，且 `page` 与 chunk 一致 `[spec 4.2/6.3]`。
3. **单请求规模**：一次最多 10 篇，超出直接拒绝 `[spec 1.4/4.1]`。
4. **安全**：输入校验、prompt 注入隔离、纯文本 DOM、密钥不入库 `[spec 4.3]`。
5. **可重建**：索引可由 PDF + catalog 幂等重建 `[spec 4.2]`。

---

# 二、增量设计方案

## 2.0 设计原则与需求追溯概览

### 2.0.1 设计原则

| 编号 | 原则 | 落地方式 | 对应需求 |
| --- | --- | --- | --- |
| P1 | 零依赖、可离线 | 全后端仅标准库 + pypdf；LLM 为可选增强 | 4.2 / 4.5 |
| P2 | 分层单向依赖 | L5→L4→L3→L2→L1→L0，禁止反向与跨层 | 4.4 |
| P3 | 先检索后生成 | 所有回答路径必须先过检索器，生成只消费片段 | 5.1 |
| P4 | 引用不可伪造 | 统一 `CitationValidator` 对 chunk_id/page/paper 三重校验 | 4.2 / 6.3 |
| P5 | 单 Agent 封闭意图 | 意图枚举固定 5 值，规则判定，无多 Agent | 5.5 |
| P6 | 强校验 + 纯文本渲染 | 入口校验层 + 前端 `textContent` | 4.3 |
| P7 | 幂等、可重建 | 索引整体重建覆盖；schema_version 守卫 | 4.2 / 4.5 |
| P8 | 全程可追溯 | 每请求一条 trace，字段采集点固定 | 4.4 / 10 |

### 2.0.2 需求到设计小节概览

| 需求 | 设计小节 | 主要落地文件 |
| --- | --- | --- |
| 5.1 概念问答 | 2.1.3.3 / 2.3.3 / 2.2.2 | `capabilities/qa.py`、`retrieval/retriever.py` |
| 5.2 速读卡 | 2.1.3.4 / 2.3.4 | `capabilities/card.py` |
| 5.3 横向对比 | 2.1.3.5 / 2.3.5 | `capabilities/compare.py` |
| 5.4 元数据 | 2.2.2 / 2.3.9 | `capabilities/metadata.py`、`tools/metadata_tool.py` |
| 5.5 单 Agent | 2.1.3.2 / 2.3.6 | `agent/orchestrator.py`、`agent/intent.py` |
| 5.6 索引 | 2.1.3.6 / 2.3.1 / 2.3.2 | `ingest/*`、`retrieval/retriever.py` |
| 6 数据约束 | 2.2.3 | 领域数据类 |
| 7.4 REST | 2.2.2 | `server.py`、`api/*` |
| 8 Skills | 2.3.9 | `skills/*/SKILL.md` |
| 9 MCP | 2.3.9 | `tools/metadata_tool.py` |
| 10 trace | 2.1.3.8 / 2.3.8 | `trace/tracer.py` |
| 12 验收 | 2.6 / 2.8 | `tests/*`、`docs/*` |

## 2.1 实现模型

### 2.1.1 上下文视图

本系统是"本地单进程 + 浏览器前端"的紧耦合结构：浏览器只与本地 REST 服务通信；后端只读写本地文件系统；仅当配置了有效 Key 时才访问外部 LLM。

```plantuml
@startuml
left to right direction
actor "研究者 / 学生" as User
actor "维护者 / 开发者" as Dev

rectangle "文献阅读与整理助手" as App {
  component "frontend/\n(index.html + app.js)" as FE
  component "backend/server.py\nREST :8000" as API
}

database "本地文件系统" as FS {
  folder "papers/\ncatalog.json + pdf/" as P
  folder "data/index/\nindex.json" as IDX
  folder "traces/\n*.json" as TR
  folder "config.json\n(可选)" as CFG
}

cloud "OpenAI 兼容 LLM\n(可选)" as LLM

User --> FE : 浏览器操作
FE --> API : HTTP/JSON (fetch)
Dev --> API : 建索引 / 健康检查
Dev --> FS : 放置 PDF / 查看 trace
API --> P : 读取 catalog 与 PDF
API --> IDX : 读取/写入索引
API --> TR : 写入 trace
API --> CFG : 读取配置
API ..> LLM : HTTPS 推理（online 时）
note right of LLM : offline 模式下不发起任何请求
@enduml
```

通信约定：

| 链路 | 协议 | 频率 | 说明 |
| --- | --- | --- | --- |
| 浏览器 → REST | HTTP/JSON | 用户每次操作 1 次 | 本地 `localhost`，CORS 放行 |
| REST → 文件系统 | 本地文件 IO | 每请求读索引；建索引时写 | 索引只读缓存于进程内 |
| REST → LLM | HTTPS | 仅 online 且每次生成 1 次 | 超时即降级，不重试超过 1 次 |
| 开发者 → 脚本 | CLI | 手动触发 | `build_index.py`、`generate_traces.py` |

### 2.1.2 服务 / 组件总体架构

采用六层结构，依赖严格单向：

| 层级 | 名称 | 职责 | 允许依赖 |
| --- | --- | --- | --- |
| L5 | 表现层 | 页面布局、交互、结果渲染 | L4（HTTP） |
| L4 | 接口层 | HTTP 解析、路由、入参校验、响应封装、CORS | L3、L2、L1、L0 |
| L3 | 编排层 | 意图判定、能力选择、终止判定、兜底、trace 汇总 | L2、L1、L0 |
| L2 | 能力层 | 问答/速读卡/对比/元数据的业务组装 | L1、L0 |
| L1 | 领域服务层 | 解析、切分、索引、检索、LLM、元数据工具、trace 写入 | L0 |
| L0 | 基础层 | 配置、错误码、日志、通用类型 | 无 |

```plantuml
@startuml
skinparam componentStyle rectangle
package "L5 表现层" {
  [frontend/index.html + app.js] as FE
}
package "L4 接口层" {
  [server.py] as SRV
  [api/routes.py] as ROUTES
  [api/handlers.py] as HANDLERS
  [api/validation.py] as VALID
}
package "L3 编排层" {
  [agent/orchestrator.py] as ORCH
  [agent/intent.py] as INTENT
}
package "L2 能力层" {
  [capabilities/qa.py] as QA
  [capabilities/card.py] as CARD
  [capabilities/compare.py] as COMPARE
  [capabilities/metadata.py] as META
}
package "L1 领域服务层" {
  [retrieval/retriever.py] as RET
  [ingest/indexer.py] as IDX
  [ingest/pdf_parser.py] as PDF
  [ingest/chunker.py] as CHUNK
  [llm/client.py + mock.py] as LLM
  [tools/metadata_tool.py] as MTOOL
  [trace/tracer.py] as TRACE
}
package "L0 基础层" {
  [config.py] as CFG
  [errors.py] as ERR
}
FE --> SRV : HTTP/JSON
SRV --> ROUTES
ROUTES --> HANDLERS
HANDLERS --> VALID
HANDLERS --> ORCH
HANDLERS --> TRACE
ORCH --> INTENT
ORCH --> QA
ORCH --> CARD
ORCH --> COMPARE
ORCH --> META
QA --> RET
QA --> LLM
CARD --> RET
CARD --> LLM
COMPARE --> RET
COMPARE --> LLM
META --> MTOOL
RET --> IDX
IDX --> PDF
IDX --> CHUNK
LLM --> CFG
TRACE --> CFG
@enduml
```

**模块职责与依赖规则**：

| 模块 | 核心职责 | 关键约束 |
| --- | --- | --- |
| `api/validation.py` | 统一校验 query 长度、paper_id 白名单、篇数、页码 | 不依赖能力层，纯函数式 |
| `agent/intent.py` | 规则化意图判定 | 只读请求字段，无副作用 |
| `agent/orchestrator.py` | 固定五步流程 + 异常兜底 + trace 收尾 | 唯一允许直接调度全部能力的位置 |
| `capabilities/*` | 业务组装，产出 `CapabilityResult` | **能力之间禁止相互 import**；不得直接写 trace 文件 |
| `retrieval/retriever.py` | 打分、过滤、Top-K、snippet | 只读索引，无写操作 |
| `ingest/*` | 解析、切分、索引构建 | 只被脚本与启动期调用；不参与在线问答链路 |
| `llm/*` | online 调用与 offline 模板 | 对外暴露统一 `generate`，能力层不感知模式 |
| `tools/metadata_tool.py` | 独立元数据查询 | 可脱离 Agent/检索单独调用 |
| `trace/tracer.py` | 采集与落盘 | 对能力层只暴露上下文对象，不暴露文件细节 |

横切关注点：`config`、`errors`、`trace` 以"依赖注入/参数传入"方式进入各层，禁止模块内自行读全局配置或自行写日志文件。

### 2.1.3 关键流程设计

#### 2.1.3.1 请求主流程 `[spec 5.5]`

```plantuml
@startuml
start
:接收 HTTP 请求;
:解析 JSON / 查询参数;
:创建 trace 上下文（trace_id、起始时间）;
:入口校验（类型/长度/白名单/篇数）;
if (校验失败?) then (是)
  :错误响应（统一信封）;
  :写 trace(error);
  stop
endif
:意图判定;
if (意图 == unsupported?) then (是)
  :返回能力清单与原因;
  :写 trace(unsupported);
  stop
endif
:选择并执行能力;
:引用真实性校验;
if (存在非法引用?) then (是)
  :剔除非法引用并记录 warning;
endif
:组装统一响应;
:写 trace;
stop
@enduml
```

固定五步：**判意图 → 选能力 → 执行 → 终止判定 → 兜底**。任何分支都必须落到"写 trace"，不允许提前 return 跳过留痕。

#### 2.1.3.2 意图路由 `[spec 5.5.1]`

采用"否决词优先 + 显式 action 优先 + 关键词打分 + 默认 qa/unsupported"的确定性规则，不调用大模型判定，保证 offline 可用与可测试。

| 优先级 | 条件 | 判定结果 | 说明 |
| --- | --- | --- | --- |
| 0 | 输入含越界意图（写论文/续写/联网搜索/下载/推荐） | `unsupported` | 最高优先级否决 |
| 1 | 显式 `action` 属于枚举 | 直接采用 | 前端可显式指定 |
| 2 | `paper_ids` 长度 ≥2 | `compare` | 多篇默认对比 |
| 3 | 含对比词（对比/比较/差异/区别/compare/vs/versus） | `compare` | 篇数不足时由能力层拒绝 |
| 4 | 含元数据词（元数据/作者/年份/发表/期刊/会议/arxiv/metadata） | `metadata` | 不触发检索 |
| 5 | 含速读词（速读/速读卡/总结/概括/摘要/card/summary） | `card` | 若多篇则改判 `compare` |
| 6 | 疑问句式（什么/如何/为什么/是否/多少/what/how/why/does） | `qa` | 默认问答 |
| 7 | 其他 | `unsupported` | 兜底并列出能力清单 |

`card` 与多篇冲突的处理：显式 `action=card` 且 `paper_ids>1` 时返回 `E_INPUT_INVALID` 并提示改走 compare；非显式时直接改判 `compare`，符合 `spec 5.2.3`。

#### 2.1.3.3 概念问答流程 `[spec 5.1]`

```plantuml
@startuml
start
:校验 query（≤2000 字符）;
:检索 Top-K 片段（可按 paper_ids 过滤）;
if (命中为空?) then (是)
  :返回 E_NO_EVIDENCE;
  :termination=no_evidence;
  stop
endif
:句子级切分与证据句打分;
if (online 可用?) then (是)
  :受约束生成（仅片段 + 必须给 chunk_id）;
else (否)
  :offline 抽取式模板生成;
endif
:引用校验（chunk_id 存在 + page 一致 + paper 一致）;
if (合法引用数 == 0?) then (是)
  :标注「未找到明确依据」;
  :termination=no_evidence;
  stop
endif
:输出 answer + citations (+ warning);
:termination=success;
stop
@enduml
```

关键规则：

1. **先检索后回答**：`qa.execute` 第一步必须调用检索器，禁止跳过。
2. **证据句选择**：对每个命中 chunk 按句切分，句子得分 = `0.6 × 句内 query 词覆盖率 + 0.4 × 所属 chunk 归一化得分`，取 Top-N（默认 3）句。
3. **offline 模板**：`根据《{paper_name}》第 {page} 页：{证据句}`，每条事实句后附带 `chunk_id`。
4. **online 约束**：prompt 只注入检索片段，要求输出"答案 + 引用 chunk_id 列表"；禁止自由发挥。
5. **降级**：online 超时/异常/输出无法解析时，回落 offline，并在 `warning` 标注 `degraded_to_offline`。
6. **无依据**：返回 `E_NO_EVIDENCE`，不生成事实性陈述。

#### 2.1.3.4 速读卡流程 `[spec 5.2]`

```plantuml
@startuml
start
:校验 paper_id 白名单;
if (索引中存在该论文?) then (否)
  :返回 E_NOT_INDEXED;
  stop
endif
:按五个字段模板逐字段检索;
:每字段选择最佳证据片段;
:逐字段生成内容（online）或抽取（offline）;
if (字段无证据?) then (是)
  :标注「原文未明确说明」;
endif
:组装 QuickReadCard + evidence 映射;
:校验全部引用;
stop
@enduml
```

字段检索模板（用于构造检索 query，限定该 `paper_id`）：

| 字段 | query 关键词模板 | 无依据占位 |
| --- | --- | --- |
| `research_question` | research question / problem / challenge / we address | 原文未明确说明 |
| `method` | we propose / method / approach / architecture / model | 原文未明确说明 |
| `data` | dataset / benchmark / training data / corpus | 原文未明确说明 |
| `main_findings` | results / outperform / achieve / findings / improve | 原文未明确说明 |
| `limitations` | limitation / future work / however / drawback | 原文未明确说明 |

`evidence` 为 `字段名 → Citation[]` 映射；有内容的字段必须至少 1 条引用，占位字段可为空数组。

#### 2.1.3.5 对比表流程 `[spec 5.3]`

```plantuml
@startuml
start
:校验 paper_ids 数量 2–5 且均在白名单;
if (越界?) then (是)
  :返回 E_COMPARE_RANGE;
  stop
endif
:构造 5 维 × N 篇矩阵;
repeat :每个 (维度, 论文) 单元格;
  :以维度关键词 + 强制 paper_id 过滤检索;
  if (无命中?) then (是)
    :单元格 =「未找到依据」;
  else (否)
    :选择证据并生成单元格文本 + source;
  endif
repeat while (还有单元格?)
:引用校验;
:组装 ComparisonTable;
stop
@enduml
```

**禁止跨篇借用**：每个单元格检索时都必须带上当前 `paper_id` 过滤条件，检索器层面隔离，组装层不得拿相邻单元格内容填补。

#### 2.1.3.6 索引构建流程 `[spec 5.6]`

```plantuml
@startuml
start
:读取 catalog.json;
if (目录缺失/不可解析?) then (是)
  :E_CATALOG_ERROR，中止;
  stop
endif
:初始化空 chunks 集合与构建报告;
repeat :遍历每篇论文;
  if (PDF 不存在?) then (是)
    :记录 skipped + warning;
  else (否)
    :按页解析文本;
    if (无文本层/损坏?) then (是)
      :记录 failed + warning;
    else (否)
      :逐页切分为 chunk;
      :收集 chunk 与页数统计;
    endif
  endif
repeat while (还有论文?)
:计算 stats;
:写临时文件后原子替换 index.json;
:输出构建报告;
stop
@enduml
```

幂等保证：每次构建从空集合开始，整体覆盖 `index.json`，不读取旧索引累加；写入采用"临时文件 + rename"避免半成品。

#### 2.1.3.7 offline / online 降级状态机 `[spec 4.2 / 5.1.3]`

```plantuml
@startuml
[*] --> Offline : 启动时无 config 或无有效 key
Offline --> OnlineReady : 检测到有效 key 且 base_url 可用
OnlineReady --> OnlineReady : 调用成功
OnlineReady --> Degraded : 超时 / 异常 / 输出不可解析
Degraded --> Offline : 本次请求使用 offline 模板
Degraded --> OnlineReady : 下一请求重新尝试
Offline --> Offline : 所有能力正常处理
@enduml
```

| 状态 | 触发条件 | 行为 | 用户感知 |
| --- | --- | --- | --- |
| Offline | 无配置/无 Key/显式 `mode=offline` | 模板化生成 | 正常结果 |
| OnlineReady | 有 Key 且配置合法 | 调用 LLM | 正常结果 |
| Degraded | 调用失败（单次超时 8s，最多 1 次重试） | 回落 offline，trace 记录 error | 正常结果 + `warning` |

模式选择优先级：请求 `mode` > 配置文件 `llm.mode` > Key 是否存在 > offline。**强制 offline 时不得发起任何外部请求**。

#### 2.1.3.8 trace 生命周期 `[spec 10]`

| 阶段 | 采集字段 | 采集方 |
| --- | --- | --- |
| 请求进入 | `trace_id`、`timestamp`、`input` | `api/handlers.py` |
| 意图判定后 | `intent` | `agent/orchestrator.py` |
| 能力选择后 | `capability`、`skill` | `agent/orchestrator.py` |
| 执行过程中 | `retrieval_hits`、`citations`、`output` | 能力层写入上下文，不直接落盘 |
| 能力结束 | `termination_reason`、`error` | 编排层统一裁决 |
| 请求结束 | `duration_ms` | `trace/tracer.py` |

落盘策略：每次请求写 `traces/runs/{trace_id}.json`；同时按能力覆盖 `traces/{qa|card|compare}_trace.json`（保留同类最近一次）。`metadata` 与 `unsupported` 只写 runs，不覆盖三条验收样例。所有字段写出前做密钥脱敏。

## 2.2 接口设计

### 2.2.1 总体设计

接口分为五类，稳定性分级如下：

| 类别 | 接口载体 | 稳定性 | 变更策略 |
| --- | --- | --- | --- |
| HTTP 接口 | 7 个 REST 端点 | 稳定 | 只增字段，不删不改语义 |
| 编排接口 | `Orchestrator.handle` | 稳定 | 入参用 `AgentRequest` 扩展 |
| 能力接口 | `Capability` 协议 | 稳定 | 新增能力实现协议，不改调用方 |
| 领域服务接口 | parser/chunker/indexer/retriever/llm/tracer | 实验 | 允许内部重构，需同步测试 |
| 工具接口 | `query_paper_metadata` | 稳定 | 参数向后兼容 |

命名与业务语言对齐：`qa`、`card`、`compare`、`metadata`、`unsupported`、`citation`、`chunk`、`retrieval_hit` 均直接使用 `spec.md` 第 2 章术语。

### 2.2.2 接口清单

#### （1）配置接口 `[T02]`

```text
load_config(path: str | None = None) -> AppConfig
```

- **业务说明**：读取 `config.json`，缺失或非法时返回 offline 配置。
- **前置条件**：无。
- **后置条件**：返回不可变配置对象；不修改环境变量。
- **异常**：不抛异常，非法 JSON 记录 warning 后回退 offline。

`AppConfig` 关键字段：`mode: Literal["offline","online"]`、`llm: LlmConfig`、`paths: PathConfig`、`timeouts: TimeoutConfig`。

#### （2）PDF 解析接口 `[T04]`

```text
parse_pdf(pdf_path: Path) -> ParseResult
```

- **业务说明**：按物理页提取文本，页码从 1 开始。
- **前置条件**：路径存在且为 PDF。
- **后置条件**：`pages` 中每项 `page` 连续、`text` 已做空白归一化。
- **异常**：文件损坏/无文本层时不抛异常，返回 `ok=false` 与 `error.code=E_PARSE_FAILED`；空文本页跳过并计入 `skipped_pages`。

#### （3）切分接口 `[T05]`

```text
chunk_pages(paper_id: str, pages: list[PageText], max_chars: int = 1800, overlap: int = 150) -> list[Chunk]
```

- **业务说明**：页内按段落/句子边界切分，超长时强制切分并保留重叠。
- **前置条件**：`paper_id` 合法；`pages` 非空。
- **后置条件**：`chunk_id` 全库唯一；`len(text) ≤ 2000`；`section` 字段存在（可为空串）。
- **异常**：非法 `paper_id` 抛 `ValueError`（调用方负责转 `E_UNKNOWN_PAPER`）。

#### （4）索引接口 `[T06]`

```text
build_index(catalog_path: Path, pdf_dir: Path, out_path: Path) -> BuildReport
load_index(path: Path) -> IndexDocument
```

- **`build_index` 业务说明**：全量解析五篇论文并整体重建索引。
- **前置条件**：`catalog.json` 可解析。
- **后置条件**：`index.json` 满足 `spec 7.3`；重复调用 `chunk_count` 不变。
- **异常**：catalog 缺失抛 `CatalogError`；单篇 PDF 失败只记录，不中断整体。
- **`load_index`**：读取并校验 `schema_version`；缺失文件返回 `E_NOT_INDEXED` 语义的空索引，由上层决定提示。

#### （5）检索接口 `[T07]`

```text
Retriever(index: IndexDocument).search(
    query: str,
    paper_ids: list[str] | None = None,
    top_k: int = 8
) -> list[RetrievalHit]
```

- **业务说明**：本地词频相关度检索，支持论文过滤。
- **前置条件**：`query` 非空且 ≤2000 字符；`paper_ids` 均为白名单值。
- **后置条件**：结果按 `score` 降序；每条 `snippet` ≤300 字符；无命中返回 `[]`。
- **异常**：不抛业务异常；空索引时返回 `[]`。

#### （6）LLM 接口 `[T13]`

```text
LLMClient.is_online() -> bool
LLMClient.generate(task: str, query: str, fragments: list[RetrievalHit], output_schema: str) -> LLMResult
```

- **业务说明**：统一封装 online 调用与 offline 模板；能力层不感知具体模式。
- **前置条件**：`fragments` 非空；`output_schema` 为预定义结构标识。
- **后置条件**：`LLMResult.mode ∈ {online, offline, degraded}`；调用失败不抛异常，附 `warning`。
- **异常**：内部捕获所有网络/解析异常，转为 `ok=false` 结果。

#### （7）trace 接口 `[T14]`

```text
Tracer.begin(request: AgentRequest) -> TraceContext
Tracer.finish(context: TraceContext, result: CapabilityResult, termination_reason: str) -> TraceRecord
```

- **业务说明**：创建与收尾 trace，写入 runs 与固定样例文件。
- **前置条件**：`begin` 在请求入口调用一次。
- **后置条件**：`finish` 后 trace 可 JSON 序列化且 12 字段齐全。
- **异常**：写盘失败只记录日志，不影响主响应。

#### （8）元数据工具接口 `[T09 / spec 9]`

```text
query_paper_metadata(paper_id: str | None = None) -> ToolResult
```

- **业务说明**：从 `catalog.json` 单查或全查，不触发检索、不调用 LLM。
- **前置条件**：catalog 可用。
- **后置条件**：`paper_id` 缺省返回全部；未知返回 `E_UNKNOWN_PAPER`。
- **异常**：目录缺失/损坏返回 `E_CATALOG_ERROR`。

#### （9）能力协议 `[T15]`

```text
class Capability(Protocol):
    name: Literal["qa", "card", "compare", "metadata"]
    def execute(self, request: AgentRequest, context: RequestContext) -> CapabilityResult: ...
```

- **业务说明**：四类能力统一契约，编排层面向协议调用。
- **后置条件**：结果必须携带 `citations`、`retrieval_hits`、`termination_reason`，供 trace 直接采集。

#### （10）编排接口 `[T15]`

```text
Orchestrator.handle(request: AgentRequest) -> Envelope
```

- **业务说明**：执行固定五步流程，永不向接口层抛业务异常。
- **前置条件**：请求已通过入口校验。
- **后置条件**：返回统一信封；trace 已写入。
- **异常**：未捕获异常转 `E_INTERNAL`，`termination_reason=error`。

### 2.2.2.1 REST 接口清单 `[spec 7.4 / T16]`

| 方法 | 路径 | 用途 | 请求 | 成功 data |
| --- | --- | --- | --- | --- |
| GET | `/api/health` | 健康检查 | 无 | `{status, index_loaded, paper_count, chunk_count, mode}` |
| GET | `/api/papers` | 已索引论文 | 无 | `[{paper_id,title,year,page_count,chunk_count}]` |
| POST | `/api/agent` | 统一入口 | `{query, paper_ids?, mode?, action?}` | 意图对应结果 |
| POST | `/api/qa` | 概念问答 | `{query, paper_ids?}` | `{answer, citations, warning?}` |
| POST | `/api/card` | 速读卡 | `{paper_id}` | `QuickReadCard` |
| POST | `/api/compare` | 横向对比 | `{paper_ids:[2..5]}` | `ComparisonTable` |
| GET | `/api/metadata` | 元数据 | `paper_id?` | `PaperMeta[]` |

统一响应：

```json
{ "ok": true, "data": { }, "error": null, "trace_id": "b1f2..." }
```

失败响应：

```json
{ "ok": false, "data": null, "error": { "code": "E_UNKNOWN_PAPER", "message": "未知论文标识" }, "trace_id": "b1f2..." }
```

HTTP 状态码映射（由 handlers 集中实现，能力层不感知）：

| 错误码 | HTTP 状态 | 信封 `ok` |
| --- | --- | --- |
| `E_INPUT_INVALID` / `E_UNKNOWN_PAPER` / `E_COMPARE_RANGE` / `E_TOO_MANY_PAPERS` | 400 | false |
| `E_NOT_INDEXED` | 409 | false |
| `E_NO_EVIDENCE` | 200 | false |
| `E_UNSUPPORTED` | 200 | false |
| `E_CATALOG_ERROR` / `E_INTERNAL` | 500 | false |
| 成功 | 200 | true |

### 2.2.3 数据模型

#### 2.2.3.1 设计目标

1. 领域对象与 `spec.md` 第 2 章术语一一对应，禁止技术字段污染领域层。
2. 支撑"检索→引用→组装"的主链路，所有结果可回溯到 `chunk_id`。
3. 持久化只需两类 JSON：`catalog.json`（输入）与 `index.json`（派生）。
4. 与存量兼容：`schema_version` 守卫，新增字段可忽略。

#### 2.2.3.2 领域类图

```plantuml
@startuml
class PaperMeta {
  paper_id : str
  title : str
  authors : list[str]
  year : int
  venue : str
  arxiv_id : str
  pdf_path : str
}
class Chunk {
  chunk_id : str
  paper_id : str
  page : int
  section : str
  text : str
}
class RetrievalHit {
  chunk_id : str
  paper_id : str
  page : int
  score : float
  snippet : str
}
class Citation {
  paper_id : str
  paper_name : str
  page : int
  chunk_id : str
  snippet : str
}
class QuickReadCard {
  paper_id : str
  research_question : str
  method : str
  data : str
  main_findings : str
  limitations : str
  evidence : map[str, list[Citation]]
}
class ComparisonCell {
  dimension : str
  paper_id : str
  text : str
  source : Citation
}
class ComparisonTable {
  papers : list[str]
  dimensions : list[str]
  cells : list[list[ComparisonCell]]
}
class AgentRequest {
  query : str
  paper_ids : list[str]
  mode : str
  action : str
}
class TraceRecord {
  trace_id : str
  timestamp : str
  input : map
  intent : str
  capability : str
  skill : str
  retrieval_hits : list[RetrievalHit]
  citations : list[Citation]
  output : map
  termination_reason : str
  duration_ms : int
  error : map
}
class Envelope {
  ok : bool
  data : map
  error : map
  trace_id : str
}
PaperMeta "1" --> "*" Chunk : 拥有
Chunk "1" --> "*" RetrievalHit : 命中
RetrievalHit "1" --> "0..1" Citation : 转化
QuickReadCard "1" --> "*" Citation : evidence
ComparisonTable "1" --> "*" ComparisonCell
ComparisonCell "0..1" --> "1" Citation : source
TraceRecord "1" --> "*" RetrievalHit
TraceRecord "1" --> "*" Citation
@enduml
```

#### 2.2.3.3 对象生命周期与持久化

| 对象 | 创建时机 | 生命周期 | 持久化 |
| --- | --- | --- | --- |
| `PaperMeta` | 读取 catalog 时 | 进程内缓存 | 源文件 `papers/catalog.json` |
| `Chunk` | 建索引时 | 随索引常驻 | `data/index/index.json` |
| `RetrievalHit` | 每次检索 | 单请求 | 不持久化（进入 trace） |
| `Citation` | 能力组装时 | 单请求 | 进入响应与 trace |
| `QuickReadCard` / `ComparisonTable` | 能力输出 | 单请求 | 进入响应与 trace.output |
| `TraceRecord` | 请求结束 | 落盘 | `traces/runs/{trace_id}.json` |
| `Envelope` | 接口响应 | 单请求 | 不持久化 |

持久化策略：

1. `index.json` 采用"临时文件写入 + 原子 rename"，避免并发读到半成品。
2. 服务启动时按需加载索引到内存；文件缺失时 `/api/health` 标记 `index_loaded=false`。
3. 所有 JSON 写入前统一 UTF-8、`ensure_ascii=False`，保证中文可读。

#### 2.2.3.4 错误码与异常映射 `[spec 11]`

| 错误码 | 抛出层 | 映射位置 | 终止原因 |
| --- | --- | --- | --- |
| `E_INPUT_INVALID` | validation | handlers | error |
| `E_UNKNOWN_PAPER` | validation / metadata | handlers | error |
| `E_NOT_INDEXED` | indexer / capability | handlers | error |
| `E_NO_EVIDENCE` | qa / card / compare | capability | no_evidence |
| `E_COMPARE_RANGE` | validation / compare | handlers | out_of_range |
| `E_TOO_MANY_PAPERS` | validation | handlers | out_of_range |
| `E_UNSUPPORTED` | intent / orchestrator | orchestrator | unsupported |
| `E_CATALOG_ERROR` | metadata / indexer | handlers | error |
| `E_INTERNAL` | orchestrator 兜底 | orchestrator | error |

设计约束：能力层只抛领域错误对象（`AppError`），不关心 HTTP；接口层只做状态码与信封序列化。

## 2.3 算法与机制设计

### 2.3.1 文本清洗、切分与索引算法 `[spec 5.6 / 6.2]`

**清洗规则**（在 `pdf_parser` 内完成，切分器不感知 PDF）：

1. 合并被换行拆断的单词（行尾为连字符时拼接）。
2. 归一化连续空白为单空格，保留段落边界（双换行）。
3. 剔除每页重复出现的页眉/页脚行（同一文本在 ≥3 页同一位置出现即判定为页眉页脚）。
4. 空文本页跳过并计入 `skipped_pages`。

**section 识别**（在 `chunker` 内完成）：

- 行首匹配 `^\d+(\.\d+)*\s+[A-Z]` 或全大写短行（≤80 字符）视为章节标题。
- 标题行之后到下一个标题行之间的 chunk 继承该 `section`。
- 跨页无新标题时沿用上一页最后一个 `section`；始终无法识别时写空串（满足 `spec 6.2` 字段存在约束）。

**切分参数**：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `max_chars` | 1800 | 单 chunk 上限，硬约束 ≤2000 |
| `overlap` | 150 | 相邻 chunk 重叠字符，降低语义割裂 |
| 切分边界 | 段落 > 句子 > 字符 | 优先在自然边界切分 |
| `chunk_index` | 页内从 0 递增 | 仅页内计数，保证 `chunk_id` 稳定 |

**切分流程**：

1. 按页遍历，页内按段落切分。
2. 逐段累积到当前 chunk；若加入后超 `max_chars`，先在最后一句边界截断，开启新 chunk。
3. 单段本身超限时按句子切分，仍超限再按字符切分。
4. 新 chunk 头部复制上一 chunk 末尾 `overlap` 字符（不计入 `chunk_id` 语义）。
5. 生成 `chunk_id = {paper_id}:p{page}:c{index}`，`index` 为页内序号。

**索引结构与幂等**：

- `index.json` 顶层：`schema_version`、`built_at`（UTC ISO8601）、`papers`（已成功论文 id 列表）、`stats`、`chunks`。
- 构建从空列表开始，全部完成后写临时文件并原子替换，天然幂等。
- `stats.page_count` 为成功论文的物理页总数，`stats.chunk_count = len(chunks)`。
- 读取时若 `schema_version` 不匹配，按"需重建"处理，不尝试迁移。

### 2.3.2 本地检索算法 `[spec 5.1 / T07]`

**查询预处理**：

1. 小写化，正则提取 `[a-z0-9]+` 词元。
2. 去英文停用词（the/a/of/and/to/is/are/we/our 等）。
3. 轻量归一化：去复数后缀 `s/es`，去常见后缀 `-ing/-ed`（仅用于匹配，不回写原文）。
4. **中文→英文术语映射**：维护内置词典（如 检索→retrieval、生成→generation、密集→dense、段落→passage、数据集→dataset、局限→limitation、预训练→pretraining、对比→compare），把中文 query 扩展为英文检索词，解决"英文语料 + 中文提问"的桥接问题。

**打分模型（BM25-lite）**：

- 文档频率 `df(t)` 为包含词元的 chunk 数，`N` 为 chunk 总数。
- `idf(t) = ln((N - df + 0.5) / (df + 0.5) + 1)`。
- `tf` 饱和：`tfScore = tf * (k1 + 1) / (tf + k1 * (1 - b + b * len / avgLen))`，`k1=1.2`、`b=0.75`。
- `score = Σ idf(t) × tfScore(t) × weight(t)`。
- 词元权重：正文 1.0；在 `section` 中出现 ×1.2；在论文标题中出现 ×1.1（标题词来自 catalog，构建索引时注入权重表）。

**过滤与排序**：

1. 若指定 `paper_ids`，先做论文级过滤，再做词频打分。
2. 按 `score` 降序取 Top-K（默认 8）；`score ≤ 0` 的条目不返回。
3. 归一化：`norm_score = score / max_score`，落在 `(0,1]`，便于前端与阈值判断。
4. 低相关阈值：`norm_score < 0.15` 视为弱命中，问答中不作为唯一依据。

**snippet 生成**：定位第一个命中词，向前后各扩 120 字符，边界对齐到空格，首尾加省略号，硬截断 ≤300 字符。

**性能评估**：5 篇论文约 300–800 chunk，线性扫描 + 词典打分在标准库实现下通常 <100ms，满足 `spec 4.1` 的 P95 ≤5s；索引常驻内存，避免每请求读盘。

### 2.3.3 带出处回答与引用回溯机制 `[spec 5.1 / 6.3]`

**三步机制**：

1. **检索命中**：`retriever.search` 返回 `RetrievalHit[]`，携带 `chunk_id/paper_id/page/score/snippet`。
2. **证据句绑定**：将每个命中 chunk 切成句子，按 `0.6 × query 词覆盖率 + 0.4 × 归一化 chunk 得分` 排序，取 Top-3 句；每句继承所属 `chunk_id`、`page`、`paper_name`，形成候选 `Citation`。
3. **生成与校验**：offline 用抽取式模板，online 用受限 prompt；生成后统一进入 `CitationValidator`。

**引用校验规则**（任何一条不满足即剔除）：

| 校验项 | 规则 | 失败处理 |
| --- | --- | --- |
| 格式 | 匹配 `^{paper_id}:p\d+:c\d+$` | 剔除 |
| 存在性 | `chunk_id` 在索引中存在 | 剔除 |
| 论文一致 | `citation.paper_id == chunk.paper_id` | 剔除 |
| 页码一致 | `citation.page == chunk.page` | 剔除 |
| 片段一致 | `snippet` 是 chunk.text 的子串（允许截断省略号） | 以 chunk.text 重新截取 |

**回溯路径**：`chunk_id → 解析 paper_id/page/index → index 反查 chunk → 返回原文片段`。前端"查看原文"只需携带 `chunk_id`，无需额外接口。

**结果裁决**：

- 至少 1 条合法引用 → `termination_reason=success`，答案中每条事实句后标注 `[chunk_id]`。
- 合法引用为 0 → 若 offline 仍有检索片段，回答改为"依据有限"并仅陈述片段可支撑内容；若完全无片段 → `E_NO_EVIDENCE`，`termination_reason=no_evidence`。

### 2.3.4 速读卡组装逻辑 `[spec 5.2 / 6.4]`

1. 校验 `paper_id` 白名单与索引存在性。
2. 对五个字段分别执行"字段 query 模板 + 强制 `paper_id` 过滤"的检索，每字段取 Top-3。
3. 字段内容生成：
   - **offline**：调用共享维度检索/摘句模块（见 3.2）按字段维度选题，取**完整句**（优先含维度关键词的完整句，剔除句首截断残句、修复 ﬁ/ﬂ 连字、合并空白），正文 ≤300 字符且以完整句边界截断。
   - **online**：仅把该字段维度的 Top-3 片段交给 LLM，要求输出单字段摘要并返回所用 `chunk_id`；输出仍需经过同一摘句清洗与维度一致性校验。
4. `evidence[field] = Citation[]`：每个有内容字段至少 1 条，`snippet` 必须包含该字段正文（以正文为中心的原文子串），`page`/`chunk_id` 与命中 chunk 一致。
5. 质量守卫：字段无可靠证据时强制写占位「未在检索片段中找到可靠依据」`[spec 5.2.2 / 14.1]`；任何字段内容不得跨论文、跨维度取材（维度检索与维度一致性校验双重隔离，见 3.2/3.3）。
6. 输出前统一走引用校验，非法引用剔除并记录 warning。

### 2.3.5 对比表组装逻辑 `[spec 5.3 / 6.5]`

**结构**：`cells` 为 `维度 × 论文` 的二维数组，`cells[dim][i]` 对应 `papers[i]`。

**逐格流程**：

1. 校验 `2 ≤ len(paper_ids) ≤ 5`、去重、全部在白名单。
2. 对每个维度预定义 query 模板（方法/数据集/评价指标/主要结论/局限），拼上维度关键词。
3. 对每个 `(维度, 论文)` 独立检索，**强制** `paper_ids=[当前论文]`。
4. 有命中：取最高分证据，生成 ≤200 字符单元格文本，绑定 `source` 引用。
5. 无命中：`text="未找到依据"`，`source=null`。
6. 引用校验后返回；缺失单元格比例写入 `warning`，便于前端提示。

**禁止跨篇借用的实现保障**：检索器按 `paper_id` 过滤发生在打分之前；组装器只读取当前单元格的命中列表，不共享缓存。

**验收修复增强（见 3.2 / 3.4）**：单元格内容复用与速读卡同款的维度检索/摘句模块，摘句同样做完整句优先、去句首截断、连字修复与空白合并；写入前对「论文 × 维度」双重一致性做校验（`source.paper_id == 当前论文` 且正文维度语义与当前维度一致）。缺可靠证据时 `text="未找到依据"`、`source=null`，禁止从同论文其他维度或其他论文借用。

### 2.3.6 单 Agent 意图路由实现 `[spec 5.5]`

**实现要点**：

- 规则表数据化：`[(优先级, 匹配函数, 意图)]`，便于单测逐条覆盖。
- 匹配函数只读 `AgentRequest` 的 `query/paper_ids/action`，无副作用、无 IO。
- 越界否决词先于一切规则执行。
- 返回 `IntentResult(intent, confidence, matched_rule, reason)`；`confidence` 用于 trace 与调试，不参与分支。
- `unsupported` 必须携带 `supported_capabilities` 清单与原因，供前端展示。

**兜底清单**：越界请求（写论文、联网搜索、下载、推荐）、空白输入、无法归类的陈述句，统一 `unsupported`，禁止猜测为 `qa`。

### 2.3.7 offline / mock 与在线降级策略 `[spec 4.2 / 5.1.3]`

**模式决策顺序**：请求 `mode` → 配置 `llm.mode` → 是否存在有效 `api_key` → `offline`。

**offline/mock 生成策略**（`llm/mock.py`）：

| 任务 | 模板策略 |
| --- | --- |
| `qa` | 抽取式：取证据句，套用"根据《X》第 P 页：…"，附 chunk_id |
| `card` | 每字段取最高分句，无依据写占位 |
| `compare` | 每格取最高分句，无依据写"未找到依据" |
| `metadata` | 不经过 LLM，直接读 catalog |

**online 调用约束**：

1. prompt 中显式声明"只能使用给定片段，不得引入外部知识"。
2. 要求结构化输出（答案 + 引用 chunk_id 列表），便于解析与校验。
3. 超时 8s，最多 1 次重试；仍失败进入降级。
4. 连续 3 次失败进入 60s 冷却，期间所有请求走 offline。

**失败分类与处理**：

| 失败类型 | 处理 | `warning` |
| --- | --- | --- |
| 无 Key | 直接 offline | `offline_mode` |
| 超时/网络错误 | 本次 offline | `degraded_to_offline` |
| 返回无法解析 | 本次 offline | `invalid_llm_output` |
| 引用全部非法 | offline 重生成 | `invalid_citations_from_llm` |

**禁止项**：online 失败不得导致请求失败；offline 不得尝试任何网络调用。

### 2.3.8 trace 生成 `[spec 10 / T14 / T20]`

**TraceContext 采集模型**：

- `api/handlers` 创建上下文，写入 `trace_id`、`timestamp`、`input`（query/paper_ids/mode/action）。
- `orchestrator` 写入 `intent`、`capability`、`skill`。
- 能力层通过上下文对象追加 `retrieval_hits`、`citations`、`output`，不得自行落盘。
- 编排层收尾写入 `termination_reason`、`error`。
- `tracer` 计算 `duration_ms` 并序列化。

**脱敏规则**：`input` 中若出现 `api_key/token/authorization` 字段一律替换为 `***`；trace 与日志中禁止输出配置对象。

**写入策略**：

| 路径 | 内容 | 频率 |
| --- | --- | --- |
| `traces/runs/{trace_id}.json` | 每次请求完整 trace | 每请求 |
| `traces/qa_trace.json` | 最近一次 qa 成功/失败 trace | 覆盖 |
| `traces/card_trace.json` | 最近一次 card trace | 覆盖 |
| `traces/compare_trace.json` | 最近一次 compare trace | 覆盖 |

**可复现**：`scripts/generate_traces.py` 依次调用 qa/card/compare 三条固定请求，生成前清理目标文件，重复执行结果结构一致；脚本结束校验每条 citation 的 `chunk_id` 存在于 `index.json`。

### 2.3.9 MCP 工具与两个 Skill 落地 `[spec 8 / 9]`

**元数据工具三入口**：

| 入口 | 形态 | 说明 |
| --- | --- | --- |
| 内部函数 | `query_paper_metadata(paper_id?)` | 能力层与脚本直接调用 |
| REST | `GET /api/metadata` | 前端与外部 HTTP 调用 |
| MCP | 工具描述 JSON | 名称 `query_paper_metadata`，输入 schema `{paper_id: string, optional}`，输出 `{ok,data,error}` |

MCP 描述随 README 提供，工具实现与 REST 共用同一函数，避免逻辑分叉。

**真实 stdio MCP server（见 3.6 / T29 / T30）**：除"工具描述"外，本轮必须交付可实际启动的 `mcp_server.py`——仅用标准库、以 stdio 承载 JSON-RPC 2.0，至少实现 `initialize`、`tools/list`、`tools/call` 三个方法，暴露工具 `query_paper_metadata`（`paper_id` 可选）并复用 `backend/tools/metadata_tool.py`；配套 `mcp_settings.example.json`（无密钥）与 `scripts/check_mcp.py`，后者实际启动 server 并调用一次，把脱敏记录写入 `evidence/mcp-call.json`。

**Skill 与能力映射**：

| Skill | 触发条件 | 调用能力 | trace.skill |
| --- | --- | --- | --- |
| `paper-quick-read` | 单篇速读/总结请求 | `/api/card` 或 card 能力 | `paper-quick-read` |
| `paper-compare` | 2–5 篇对比请求 | `/api/compare` 或 compare 能力 | `paper-compare` |

**SKILL.md 七节固定结构**：触发条件、输入、步骤、输出模板、引用要求、失败兜底、最小验收案例。步骤中必须写明"先检索、后组装、再校验引用"，输出模板用 Markdown 表格/字段列表，最小验收案例给出可直接调用的请求体与期望结构。

**触发记录**：Skill 被调用时，编排层在 trace 的 `skill` 字段写入 Skill 名；非 Skill 路径写 `null`。这是 `spec 8` 的可查询触发记录要求。

## 2.4 前端交互设计 `[spec 4.3 / 5.x / T17]`

### 2.4.1 布局与信息架构

- **桌面（≥768px）**：左右分栏。左侧 320px 为论文列表、模式切换（offline/online）、健康状态；右侧主区为四个功能页签。
- **移动（<768px）**：上下堆叠，侧栏折叠为顶部选择器，主区单列。
- 无外部 UI 框架，使用 CSS Grid/Flex 手写布局，`styles.css` 独立维护。

四个功能区：

| 区域 | 主要控件 | 结果展示 |
| --- | --- | --- |
| 问答 | 问题输入、论文多选、提交 | 答案正文 + 引用列表（论文名/页码/chunk_id/片段） |
| 速读卡 | 单篇下拉、生成 | 五字段卡片 + 每字段证据页码 |
| 对比 | 2–5 篇多选、生成 | 维度 × 论文表格，单元格附来源 |
| 元数据 | 单篇或全部、查询 | 书目信息列表 |

### 2.4.2 交互状态与请求封装

- `app.js` 内部分区：`api`（fetch 封装）、`state`（当前页签/选中论文/结果）、`render`（DOM 构建）、`events`（事件绑定）、`mock`（无后端回退）。
- `api.request(path, options)` 统一处理：超时、非 2xx、`{ok,data,error,trace_id}` 解包；失败时展示 `error.code + message`，不吞错。
- 加载态：按钮禁用 + 文案"处理中"；错误态：顶部提示条；空结果：显式"未找到依据"。
- 请求 `trace_id` 展示在结果角落，便于对照 `traces/`。

### 2.4.3 渲染安全与 mock 模式

- **XSS 防护**：所有动态文本一律 `textContent`；引用片段、答案、单元格不得使用 `innerHTML`。需要结构化展示时用 `document.createElement` 组装节点。
- **mock-data.js**：内置 5 篇论文元数据、示例问答/卡片/对比结果；当 `?mock=1` 或后端不可达时启用，保证无后端也能演示。
- 模式标识：页面顶部显示 `offline / online / mock`，避免用户误解结果来源。

## 2.5 目录结构落地

```text
paper-reading-assistant/
├── README.md                         # 安装/运行/PDF 准备/MCP 配置/测试/示例/限制
├── requirements.txt                  # 仅 pypdf
├── .gitignore                        # 仅忽略 config.json/临时物/__pycache__/.venv；保留 data/index/index.json 与 traces/*.json、traces/runs/*.json
├── config.example.json               # LLM 配置占位，不含真实 Key
├── mcp_server.py                     # 标准库 stdio JSON-RPC MCP server（initialize/tools/list/tools/call）
├── mcp_settings.example.json         # MCP 客户端配置示例，不含真实 Key
├── design.md                         # 本技术设计文档
├── papers/
│   ├── catalog.json                  # 5 篇元数据（唯一权威来源）
│   └── pdf/                          # 用户放置 PDF
├── backend/
│   ├── __init__.py
│   ├── server.py                     # http.server 启动、静态托管、CORS
│   ├── config.py                     # 配置加载与 offline 回退
│   ├── errors.py                     # AppError、错误码常量
│   ├── api/
│   │   ├── routes.py                 # 路径 → handler 映射
│   │   ├── handlers.py               # 信封封装、状态码映射
│   │   └── validation.py             # 类型/长度/白名单/篇数校验
│   ├── ingest/
│   │   ├── pdf_parser.py             # 页级解析与清洗
│   │   ├── chunker.py                # 切分、section 识别、chunk_id
│   │   └── indexer.py                # 全量重建、原子写、加载
│   ├── retrieval/
│   │   └── retriever.py              # BM25-lite、过滤、Top-K、snippet
│   ├── agent/
│   │   ├── orchestrator.py           # 五步流程、兜底、trace 收尾
│   │   ├── intent.py                 # 规则化意图判定
│   │   └── capabilities.py           # 能力注册表与协议
│   ├── capabilities/
│   │   ├── qa.py                     # 问答组装与引用
│   │   ├── card.py                   # 速读卡五字段
│   │   ├── compare.py                # 对比矩阵
│   │   └── metadata.py               # 元数据能力包装
│   ├── llm/
│   │   ├── client.py                 # online 调用、超时、降级
│   │   └── mock.py                   # offline 模板生成
│   ├── tools/
│   │   └── metadata_tool.py          # query_paper_metadata 独立工具
│   └── trace/
│       └── tracer.py                 # 上下文、脱敏、落盘
├── data/
│   └── index/index.json              # 派生索引，可重建
├── traces/
│   ├── runs/                         # 每请求全量 trace
│   ├── qa_trace.json                 # 固定验收样例
│   ├── card_trace.json
│   └── compare_trace.json
├── frontend/
│   ├── index.html                    # 单页结构
│   ├── styles.css                    # 手写响应式布局
│   ├── app.js                        # fetch/state/render/events
│   └── mock-data.js                  # 无后端演示数据
├── skills/
│   ├── paper-quick-read/SKILL.md     # 七节式 Skill
│   └── paper-compare/SKILL.md
├── tests/
│   ├── fixtures/                     # 小样本 PDF、假 catalog、假 index
│   └── test_*.py                     # 覆盖 T04–T16
├── scripts/
│   ├── build_index.py                # CLI 建索引
│   ├── generate_traces.py            # 生成三条验收 trace（有真实索引时优先真实索引）
│   └── check_mcp.py                  # 实跑 MCP server 并写脱敏调用记录
├── prompts/                          # 本轮实际开发提示词摘要（不含密钥）
│   ├── spec-sdd.md                   # spec/SDD 提示词摘要
│   ├── coding.md                     # 编码实现提示词摘要
│   └── acceptance-fix.md             # 验收修复提示词摘要
├── evidence/                         # 本轮真实验收证据（不含密钥）
│   ├── mcp-call.json                 # 脱敏 MCP 调用记录
│   └── codearts-usage.md             # CodeArts 会话动作时间线
└── docs/
    ├── test-report.md                # 测试范围/用例数/通过率（真实数据）
    └── acceptance-evidence.md        # A1–A11 证据映射（最终结论）
```

## 2.6 测试策略 `[spec 12 / T21]`

### 2.6.1 测试分层

| 层级 | 范围 | 手段 | 是否依赖网络/真实 PDF |
| --- | --- | --- | --- |
| 单元测试 | parser/chunker/indexer/retriever/validation/metadata | `unittest` + `tests/fixtures` 小样本 | 否 |
| 能力测试 | qa/card/compare | 注入假索引 + mock LLM | 否 |
| 编排测试 | intent/orchestrator | 规则表逐条 + 能力桩 | 否 |
| 接口测试 | 7 个 REST 端点 | 启动服务或直接调用 handler | 否 |
| 安全测试 | 注入、XSS、密钥泄露 | 恶意输入样例 + 静态检查 | 否 |
| 端到端 | 建索引→问答→卡片→对比→trace | 真实 5 篇 PDF（本地） | 否 |

### 2.6.2 用例矩阵

| 测试文件 | 核心断言 | 对应任务 | 对应验收 |
| --- | --- | --- | --- |
| `test_pdf_parser.py` | 页数>0、文本非空、损坏文件返回错误 | T04 | A1 |
| `test_chunker.py` | `chunk_id` 格式/唯一、page 一致、≤2000 字符 | T05 | A1 |
| `test_indexer.py` | 5 篇入库、字段完整、重复构建幂等 | T06 | A1 / A7 |
| `test_retriever.py` | 命中含关键词、可回溯 page、无关 query 低分/空 | T07 | A2 |
| `test_validation.py` | 空/超长/非法 id/篇数越界/超 10 篇、注入不改行为 | T08 | A10 |
| `test_metadata.py` | 单查/全查/未知/目录缺失 | T09 | A5 |
| `test_qa.py` | 至少 1 条合法引用、无命中不伪造 | T10 | A2 |
| `test_card.py` | 五字段齐全、evidence 完整、占位正确 | T11 | A3 |
| `test_compare.py` | 2–5 篇、5 维矩阵、逐格 source、越界拒绝 | T12 | A4 |
| `test_agent_flow.py` | 四意图路由、unsupported 兜底、trace 生成、异常转 E_INTERNAL | T15 | A7 / A11 |
| `test_api.py` | 7 端点状态码与信封、非法入参错误码 | T16 | A9 |
| `test_trace.py` | 12 字段完整、可序列化、引用可回溯 | T14/T20 | A7 |

### 2.6.3 fixtures 与执行

- `tests/fixtures/` 放置 1–2 页的微型 PDF 与预生成 `index.json`，保证测试不依赖用户下载的论文。
- LLM 测试通过注入 `FakeLLMClient` 模拟成功/超时/非法输出三种情况。
- 一键运行：`python -m unittest discover -s tests`。
- 通过标准：全部用例通过；若真实 PDF 缺失，端到端用例标记 skip 并在测试报告说明。
- 测试报告记录：用例数、通过率、失败项、运行命令、环境版本。

## 2.7 DFX 落地

| DFX 项 | 设计手段 | 验证 |
| --- | --- | --- |
| 性能 `[4.1]` | 索引常驻内存；线性扫描 + BM25-lite；Top-K 截断；单请求只读一次索引 | 检索 <100ms；P95 目标在测试报告记录 |
| 可靠性 `[4.2]` | offline 默认；引用校验；索引原子写与幂等 | 无 Key 全能力测试；重建两次数量一致 |
| 安全 `[4.3]` | 入口校验；prompt 只注入片段；`textContent`；config 忽略与脱敏 | `test_validation`；前端 XSS 用例；`.gitignore` 检查 |
| 可维护性 `[4.4]` | 分层单向依赖；统一错误码；结构化日志；每请求 trace | 代码评审；trace 字段测试 |
| 兼容性 `[4.5]` | Python 3.12 标准库；响应只增字段；`schema_version` | 启动验证；旧索引重建 |

## 2.8 需求追溯矩阵

| 需求编号 | 设计小节 | 主要文件 | 任务 | 验收 |
| --- | --- | --- | --- | --- |
| 5.1 概念问答 | 2.1.3.3 / 2.3.3 / 2.2.2 | `capabilities/qa.py`、`retrieval/retriever.py` | T10 | A2 |
| 5.2 速读卡 | 2.1.3.4 / 2.3.4 | `capabilities/card.py` | T11 | A3 |
| 5.3 横向对比 | 2.1.3.5 / 2.3.5 | `capabilities/compare.py` | T12 | A4 |
| 5.4 元数据 | 2.2.2 / 2.3.9 | `capabilities/metadata.py`、`tools/metadata_tool.py` | T09 | A5 |
| 5.5 单 Agent | 2.1.3.2 / 2.3.6 | `agent/orchestrator.py`、`agent/intent.py` | T15 | A7 |
| 5.6 索引构建 | 2.1.3.6 / 2.3.1 | `ingest/pdf_parser.py`、`chunker.py`、`indexer.py` | T04–T06 | A1 |
| 6.1 Paper 约束 | 2.2.3 | `api/validation.py`、`papers/catalog.json` | T03/T08 | A1 |
| 6.2 Chunk 约束 | 2.3.1 | `ingest/chunker.py` | T05 | A1 |
| 6.3 Citation 约束 | 2.3.3 | `capabilities/*`、引用校验 | T10–T12 | A2–A4 |
| 6.4 QuickReadCard | 2.3.4 | `capabilities/card.py` | T11 | A3 |
| 6.5 ComparisonTable | 2.3.5 | `capabilities/compare.py` | T12 | A4 |
| 7.1 目录结构 | 2.5 | 全项目 | T01 | A9 |
| 7.2 catalog 契约 | 2.2.3 / 1.2 | `papers/catalog.json` | T03 | A1 |
| 7.3 index 契约 | 2.3.1 | `data/index/index.json` | T06 | A1 |
| 7.4 REST 契约 | 2.2.2.1 | `server.py`、`api/*` | T16 | A9 |
| 8.1 quick-read Skill | 2.3.9 | `skills/paper-quick-read/SKILL.md` | T18 | A6 |
| 8.2 compare Skill | 2.3.9 | `skills/paper-compare/SKILL.md` | T19 | A6 |
| 9.1 元数据工具 | 2.3.9 | `tools/metadata_tool.py` | T09 | A5 |
| 9.2 工具暴露 | 2.3.9 | `README.md`、`api/routes.py` | T16/T24 | A5/A9 |
| 10 trace | 2.1.3.8 / 2.3.8 | `trace/tracer.py`、`scripts/generate_traces.py` | T14/T20 | A7 |
| 11 错误码 | 2.2.3.4 | `errors.py`、`api/handlers.py` | T08/T16 | A10 |
| 4.1 性能 | 2.3.2 / 2.7 | `retrieval/retriever.py` | T07 | A1–A4 |
| 4.2 可靠性 | 2.3.7 / 2.7 | `llm/*`、引用校验 | T13 | A11 |
| 4.3 安全 | 2.4.3 / 2.7 | `validation.py`、`app.js`、`.gitignore` | T08/T17 | A10 |
| 4.4 可维护性 | 2.1.2 / 2.3.8 | 分层结构与 trace | T14/T15 | A8 |
| 4.5 兼容性 | 2.5 / 2.7 | 目录与依赖 | T01/T02 | A9 |
| 12 A1–A11 | 2.6 / 2.7 | `tests/*`、`docs/*` | T21–T25 | 全部 |

---

# 三、验收修复增量设计方案

> 本章对应 `spec.md` 第 14 章与 `tasks.md` 阶段九（T26–T35），为对第二章基线设计的**增量修订**；如与第二章冲突，以本章为准。全章与验收标准 A1–A11 保持可追溯（见 3.10）。
>
> **共同约束（红线）**：不修改 `papers/pdf/` 下 PDF；不执行外部网络请求；不提交任何 API Key；不用演示数据覆盖真实索引（`data/index/index.json` 为 5 篇 / 83 页 / 243 chunks 的交付基线）。

## 3.1 验收修复的存量功能关系分析

### 3.1.1 需修复的存量实现（已实现，但质量不达标）

| 需求功能 | 存量实现 | 代码位置 | 现有缺陷（判定依据） | 匹配度 |
| --- | --- | --- | --- | --- |
| 速读卡维度专属检索 | `FIELD_QUERIES` 五字段词表 + `retriever.search(top_k=3)` | `backend/capabilities/card.py:17-23,65-66` | 词表与 spec 14.1 不一致（缺 encoder/retriever/dev/test/corpus/conclusion/achieve/future work/only 等）；仅取 `hits[0]`，无维度一致性校验，易跨维度错配 | 50% |
| 速读卡完整句摘句 | `offline_card_field` → `first_sentence` | `backend/llm/mock.py:17-44` | 取"首句"但不去句首截断残句、不修 ﬁ/ﬂ 连字、不合并空白；真实 trace 出现 `research_question="ectors."` 碎片 | 25% |
| 速读卡无依据占位 | 常量 `PLACEHOLDER="原文未明确说明"` | `backend/capabilities/card.py:25` | 文案与 spec 5.2.2 / 14.1 要求的「未在检索片段中找到可靠依据」不一致 | 75% |
| 速读卡 evidence 一致性 | 正文取 `first_sentence`，`snippet` 取 `text[:300]` | `backend/capabilities/card.py:72-82` | 正文与 evidence 片段来源不统一，可能正文不在 snippet 内，违背 spec 6.4 evidence 一致性 | 50% |
| 对比表维度检索/摘句 | `DIM_QUERIES` + `offline_compare_cell`（再次实现一套） | `backend/capabilities/compare.py:19-25,63-64`、`backend/llm/mock.py:47-51` | 与 card 逻辑重复且词表不一致；同样存在截断/连字问题；未复用共享逻辑，违反 spec 14.2「复用同款逻辑」 | 50% |
| `.gitignore` 交付忽略 | 忽略 `data/`、`traces/` | `.gitignore:3-4` | 误把索引 `data/index/index.json` 与 `traces/*.json`、`traces/runs/*.json` 一并忽略，导致 A7/A8 交付物无法提交 | 25% |
| MCP 工具真实暴露 | 仅 README 的"工具描述"，无 server | `（缺失 mcp_server.py）` | 无 stdio JSON-RPC server、无配置示例、无自检、无脱敏调用记录，不满足 spec 5.4.5 / 9.2 / 14.4 | 0% |
| 测试报告与验收证据 | `docs/test-report.md`、`docs/acceptance-evidence.md` | `docs/*.md` | 仍写"pypdf 未安装 / 跳过 1 / 演示索引 chunk_count=10 / 部分满足"，与真实 5 篇、83 页、243 chunks 不符 | 25% |
| 开发过程留痕 | 无 `prompts/`、无 `evidence/codearts-usage.md` | `（缺失）` | 缺本轮提示词摘要与会话时间线，不满足 spec 14.5 | 0% |

### 3.1.2 需新增的组件与交付物

按模块分组列出新增项、输入、输出/核心逻辑、依赖、需求、任务：

| 模块 | 新增项 | 输入 | 输出 / 核心逻辑 | 依赖 | 需求 | 任务 |
| --- | --- | --- | --- | --- | --- | --- |
| 共享维度检索/摘句 | `backend/retrieval/dimension.py` | `retriever`、`paper_id`、维度键、`max_len` | 维度词表 + 完整句摘句 + 维度一致性校验，供 card/compare 复用 | `retriever` | 5.2/5.3/14.1/14.2 | T26/T27 |
| MCP server | `mcp_server.py` | stdio JSON-RPC 请求 | 支持 initialize/tools/list/tools/call，暴露 `query_paper_metadata` | `tools/metadata_tool.py` | 5.4.5/9.2/14.4 | T29 |
| MCP 配置示例 | `mcp_settings.example.json` | 无 | 客户端启动配置示例（无密钥） | T29 | 14.4 | T30 |
| MCP 自检 | `scripts/check_mcp.py` | 无 | 实跑 server，写脱敏调用记录 | T29 | 5.4.6/14.4 | T30 |
| MCP 调用记录 | `evidence/mcp-call.json` | check_mcp 运行结果 | 三类请求—响应摘要 + 脱敏标记 | T30 | 5.4.6/14.4 | T30 |
| 提示词摘要 | `prompts/spec-sdd.md`、`coding.md`、`acceptance-fix.md` | 本轮实际提示词 | 三类摘要（不含密钥） | 无 | 14.5 | T31 |
| 会话记录 | `evidence/codearts-usage.md` | 本轮实际动作 | 按时间顺序时间线（不编造、无密钥） | 无 | 14.5 | T32 |
| 文档更新 | `docs/test-report.md`、`docs/acceptance-evidence.md`、`README.md` | 真实产物 | 真实数据与最终结论 | 各修复任务 | 14.5 | T33/T34 |
| 质量回归 | `tests/test_card.py`、`tests/test_compare.py` 增补 | 真实/样例索引 | 断言维度一致、完整句、无截断、占位正确 | dimension 模块 | 14.1/14.2 | T26/T27 |

## 3.2 共享维度检索/摘句模块设计（card 与 compare 复用基座）

### 3.2.1 定位与复用关系

`backend/retrieval/dimension.py` 位于 **L1 领域服务层**，被 L2 的 `capabilities/card.py`、`capabilities/compare.py` 复用。它属于"共享领域服务"，不是 `Capability` 实现，因此不违反第二章"能力之间禁止相互 import"的约束，且符合 L2→L1 的单向依赖。

```plantuml
@startuml
skinparam componentStyle rectangle
package "L2 能力层" {
  [capabilities/card.py] as CARD
  [capabilities/compare.py] as COMPARE
}
package "L1 领域服务层" {
  [retrieval/dimension.py\n维度词表 + 完整句摘句 + 一致性校验] as DIM
  [retrieval/retriever.py] as RET
  [ingest/indexer.py\nIndexDocument] as IDX
}
CARD --> DIM : search_dimension / pick_dimension_evidence
COMPARE --> DIM : 复用同款逻辑
DIM --> RET : search(query, paper_ids 过滤)
RET --> IDX : 只读 chunk
@enduml
```

设计收益：维度词表、摘句清洗、一致性判定"单点定义、两处复用"，从机制上保证速读卡与对比表的摘句规则一致（spec 14.2 的"复用同款逻辑"）。

### 3.2.2 维度词表与字段映射

`DIMENSION_TERMS` 以 spec 14.1 给定的五组词表为准，并为对比表的"评价指标"维度补一个 `metric` 键，保证 6 个维度键覆盖 card 五字段与 compare 五维度：

| 维度键 | card 字段 | compare 维度名 | 关键词表 `DIMENSION_TERMS` |
| --- | --- | --- | --- |
| `research_question` | `research_question` | — | `problem` / `question` / `challenge` |
| `method` | `method` | 方法 | `we propose` / `model` / `encoder` / `retriever` / `training method` / `approach` / `architecture` |
| `data` | `data` | 数据集 | `dataset` / `training` / `dev` / `test` / `benchmark` / `corpus` |
| `metric` | — | 评价指标 | `metric` / `evaluation` / `accuracy` / `exact match` / `recall` / `EM` / `F1` |
| `main_findings` | `main_findings` | 主要结论 | `results` / `conclusion` / `improve` / `outperform` / `achieve` |
| `limitations` | `limitations` | 局限 | `limitation` / `future work` / `not` / `only` / `however` / `drawback` |

映射常量：`FIELD_TO_DIMENSION`（card 字段名 → 维度键）、`COMPARE_DIMENSION_TO_KEY`（compare 中文维度名 → 维度键）。

### 3.2.3 接口设计（签名，不含实现）

```text
# backend/retrieval/dimension.py

DIMENSION_TERMS: dict[str, tuple[str, ...]]
FIELD_TO_DIMENSION: dict[str, str]           # card 字段 → 维度键
COMPARE_DIMENSION_TO_KEY: dict[str, str]     # compare 维度名 → 维度键

@dataclass
class DimensionEvidence:
    text: str          # 完整句正文（已清洗）
    paper_id: str
    page: int
    chunk_id: str
    snippet: str       # 以 text 为中心的原文子串（保证 text ⊆ snippet）
    dimension: str     # 维度键
    consistent: bool   # 维度一致性判定结果

def normalize_text(text: str) -> str
def split_sentences(text: str) -> list[str]
def is_truncated_head(sentence: str) -> bool
def extract_complete_sentence(text: str, dimension_key: str, max_len: int) -> str
def search_dimension(retriever, paper_id: str, dimension_key: str, top_k: int = 3) -> list[RetrievalHit]
def pick_dimension_evidence(retriever, paper_id: str, dimension_key: str, max_len: int) -> DimensionEvidence | None
```

接口契约：

| 函数 | 业务说明 | 前置条件 | 后置条件 / 异常 |
| --- | --- | --- | --- |
| `normalize_text` | 连字还原 + 空白合并 + 去控制符 | 任意字符串 | 返回规整文本；不抛异常 |
| `split_sentences` | 按 `[.!?。！？]` 及结尾切分，过滤空句 | 规整文本 | 返回句子列表 |
| `is_truncated_head` | 判定句子是否为"句首被截断的半句" | 单句 | 返回 bool（true=残句，应丢弃） |
| `extract_complete_sentence` | 在文本中选与维度相关的完整句并按 `max_len` 完整句边界截断 | `dimension_key` 合法 | 无合格完整句时返回空串（触发占位），不返回残句 |
| `search_dimension` | 用维度词表构造多词查询，`paper_ids=[paper_id]` 强制过滤后检索并按维度重排 | `paper_id` 已校验 | 无命中返回 `[]`；不跨论文 |
| `pick_dimension_evidence` | 组合检索 + 摘句 + 一致性，产出单条证据 | `paper_id` 在索引中 | 无可靠证据返回 `None`；否则返回 `DimensionEvidence` |

### 3.2.4 完整句摘句算法

```plantuml
@startuml
start
:输入命中 chunk.text、维度键、max_len;
:normalize_text（ﬁ→fi、ﬂ→fl、ﬀ→ff、ﬃ→ffi、ﬄ→ffl；\s+→单空格；strip）;
:split_sentences 切分为候选句;
:逐句判定;
if (is_truncated_head 为真?) then (是)
  :丢弃句首截断残句;
else (否)
  :计算该句维度关键词命中数;
endif
:候选按(关键词命中数, 完整度, chunk 归一化得分)降序;
if (存在关键词命中>0 的完整句?) then (是)
  :取首句, 按完整句边界截断到 ≤max_len;
  :返回正文;
else (否)
  :返回空串（上层写占位）;
endif
stop
@enduml
```

规则要点：

1. **连字与空白**：`normalize_text` 使用固定连字映射表还原 `ﬁ/ﬂ/ﬀ/ﬃ/ﬄ`，并把连续空白归一为单空格，消除 PDF 抽取产生的断词与多余空白。
2. **句首截断判定**：句首字符非大写字母、非数字、非引号/括号开头（如 `ectors.`、`been used as…`、`assage is also…`），或首 token 为明显残尾时判定为截断残句并丢弃，回退到下一完整句。
3. **维度一致性**：仅当句内含该维度至少 1 个关键词时作为候选；无关键词命中的句子不采用，避免"通用句/他维度句"填入（如 `been used as the standard method…` 不得填入 `limitations`）。
4. **完整句优先**：以完整句为单位输出，按完整句边界截断，绝不产生新的半句碎片；无法得到"完整且相关"的句子时返回空串，由上层写占位。
5. **证据一致**：`snippet` 由命中 chunk 原文以选中句为中心截取，确保 `正文 ⊆ snippet`，`page`/`chunk_id` 直接取自该命中 chunk，最终仍过 `validate_citations` 二次校验。

## 3.3 速读卡修复设计（T26 / spec 14.1 / A3）

字段 → 维度键映射沿用 `FIELD_TO_DIMENSION`（`research_question→research_question`、`method→method`、`data→data`、`main_findings→main_findings`、`limitations→limitations`）。

```plantuml
@startuml
start
:校验 paper_id 白名单与索引存在性;
repeat :对五个字段;
  :dimension_key = FIELD_TO_DIMENSION[field];
  :ev = pick_dimension_evidence(retriever, paper_id, dimension_key, max_len=300);
  if (ev 为 None?) then (是)
    :field = "未在检索片段中找到可靠依据";
    :evidence[field] = [];
  else (否)
    :field = ev.text（完整句）;
    :evidence[field] = [{paper_id, paper_name, page=ev.page, chunk_id=ev.chunk_id, snippet=ev.snippet}];
  endif
repeat while (还有字段?)
:整体 validate_citations 二次校验;
:组装 QuickReadCard;
stop
@enduml
```

质量自检判据（对应 spec 14.1 验收条件）：

1. 每个有内容字段正文含本维度关键词，且 `evidence[field].chunk_id` 存在于 `index.json`、`page` 与 chunk 一致。
2. 正文无句首截断残句（如 `ectors.`）、无 `ﬁ/ﬂ` 连字、无多余空白；正文为完整句。
3. `正文 ⊆ evidence.snippet`。
4. 无可靠依据字段显示「未在检索片段中找到可靠依据」，不得编造。

回归测试：`tests/test_card.py` 增补"字段-维度一致、完整句、占位文案、正文∈snippet"断言；对 5 篇真实论文抽查逐字段比对正文与 evidence。

## 3.4 对比表修复设计（T27 / spec 14.2 / A4）

compare 五维度经 `COMPARE_DIMENSION_TO_KEY` 映射到维度键（方法→`method`、数据集→`data`、评价指标→`metric`、主要结论→`main_findings`、局限→`limitations`），逐格复用 `pick_dimension_evidence`。

```plantuml
@startuml
start
:校验 2≤len(paper_ids)≤5、去重、白名单;
repeat :遍历维度 × 论文 单元格;
  :dimension_key = COMPARE_DIMENSION_TO_KEY[dimension];
  :ev = pick_dimension_evidence(retriever, paper_id=当前论文, dimension_key, max_len=200);
  if (ev 为 None 或 !ev.consistent 或 ev.paper_id≠当前论文?) then (是)
    :cell.text = "未找到依据"; cell.source = null;
  else (否)
    :cell.text = ev.text（完整句）; cell.source = {page, chunk_id, snippet, ...};
  endif
repeat while (还有单元格?)
:缺证据比例写入 warning;
:整体 validate_citations;
stop
@enduml
```

双重一致保障：

1. **论文一致**：检索与摘句均以 `paper_ids=[当前论文]` 强制过滤（打分前过滤），组装器只读当前单元格命中，不共享缓存。
2. **维度一致**：`pick_dimension_evidence` 已按当前维度关键词做候选筛选与一致性判定；不满足则整格置缺失，绝不从同论文其他维度或其他论文借用（spec 14.2.3 / 6.5）。
3. **复用同一逻辑**：与速读卡共用 `dimension.py`，仅 `max_len`（200）不同，确保两能力摘句规则一致。

回归测试：`tests/test_compare.py` 增补"方法/数据集/局限单元格无错配、空单元 source=null 且不借用"断言；对 2–5 篇真实论文抽查逐格比对。

## 3.5 `.gitignore` 策略修正（T28 / spec 14.3 / A7 / A8）

目标：只忽略密钥与运行临时物，**保留** `data/index/index.json`、`traces/*.json`、`traces/runs/*.json`。修正后的规则集合：

```text
# 密钥与本地配置
config.json
config.local.json
config.*.json
.env
# 运行临时 / 缓存
__pycache__/
*.pyc
.venv/
venv/
.DS_Store
data/chunks/
data/**/*.tmp
*.log
!evidence/*.log
# 说明：不忽略 data/ 目录整体，也不忽略 traces/ 目录整体；
#       因此 data/index/index.json、traces/*.json、traces/runs/*.json 会被正常跟踪。
```

关键改动与理由：

1. 删除对 `data/`、`traces/` 的**目录级**忽略，改为仅忽略 `data/chunks/`（可选中间产物）与临时后缀。
2. `*.log` 忽略运行日志，但以 `!evidence/*.log` 保留 `evidence/` 下的证据日志。
3. 验证：`git check-ignore -v data/index/index.json traces/qa_trace.json traces/runs/*.json` 应**无输出**（即未被忽略）。

## 3.6 真实 MCP server 设计（T29 / T30 / spec 5.4 / 9 / 14.4 / A5）

### 3.6.1 组成

| 文件 | 职责 |
| --- | --- |
| `mcp_server.py` | 仅用 Python 标准库实现的 stdio JSON-RPC 2.0 server |
| `mcp_settings.example.json` | MCP 客户端启动配置示例（无密钥） |
| `scripts/check_mcp.py` | 以子进程方式实际启动 server，依次调用三类方法并落盘脱敏记录 |
| `evidence/mcp-call.json` | 脱敏后的调用记录（含 initialize/tools/list/tools/call 摘要与脱敏标记） |

### 3.6.2 协议与方法

stdio 逐行承载 JSON-RPC 2.0 请求—响应；server 逐行读取 stdin、写 stdout。支持方法：

| 方法 | 请求 params | 响应 result |
| --- | --- | --- |
| `initialize` | `{protocolVersion, capabilities, clientInfo}` | `{protocolVersion, capabilities:{tools:{}}, serverInfo:{name:"paper-reading-assistant", version}}` |
| `tools/list` | `{}` | `{tools:[{name:"query_paper_metadata", description, inputSchema}]}` |
| `tools/call` | `{name:"query_paper_metadata", arguments:{paper_id?}}` | `{content:[{type:"text", text: JSON(result)}], isError: bool}` |

错误映射（JSON-RPC）：未知方法 `-32601`；参数非法 `-32602`；内部错误 `-32603`。约束：server 仅调用 `backend/tools/metadata_tool.query_paper_metadata`，**不触达检索器、不调用大模型**。

```plantuml
@startuml
participant "MCP 客户端 / check_mcp.py" as C
participant "mcp_server.py\n(stdio JSON-RPC)" as S
participant "metadata_tool\nquery_paper_metadata" as T
database "papers/catalog.json" as DB
C -> S : initialize
S --> C : protocolVersion + capabilities + serverInfo
C -> S : tools/list
S --> C : tools[]（query_paper_metadata + inputSchema）
C -> S : tools/call(paper_id="dpr")
S -> T : query_paper_metadata("dpr")
T -> DB : 读取目录
DB --> T : 记录
T --> S : {ok, data, error}
S --> C : content[text=JSON(result)]
@enduml
```

### 3.6.3 工具输入 schema

```json
{
  "type": "object",
  "properties": {
    "paper_id": {"type": "string", "description": "论文标识（dpr/fid/rag/realm/atlas），缺省返回全部"}
  },
  "required": []
}
```

### 3.6.4 配置示例（无密钥）

`mcp_settings.example.json` 形如：`{"mcpServers":{"paper-reading-assistant":{"command":"python","args":["mcp_server.py"]}}}`，仅含启动命令，不含任何密钥。

### 3.6.5 自检与脱敏记录

`scripts/check_mcp.py`：用 `subprocess` 启动 `mcp_server.py`，依次发送 `initialize` → `tools/list` → `tools/call(paper_id="dpr")` 三条请求，读取响应后做脱敏（`api_key/token/authorization` → `***`），写出 `evidence/mcp-call.json`：

```json
{
  "generated_at": "<UTC ISO8601>",
  "transport": "stdio",
  "server": "paper-reading-assistant",
  "redacted": true,
  "exchanges": [
    {"method": "initialize", "request_summary": "...", "response_summary": "...", "ok": true},
    {"method": "tools/list", "request_summary": "...", "response_summary": "...", "ok": true},
    {"method": "tools/call", "arguments": {"paper_id": "dpr"}, "response_summary": "...", "ok": true}
  ]
}
```

## 3.7 `prompts/` 与 `evidence/codearts-usage.md` 设计（T31 / T32 / spec 14.5 / A8）

### 3.7.1 `prompts/` 三类提示词摘要

| 文件 | 内容摘要 | 约束 |
| --- | --- | --- |
| `prompts/spec-sdd.md` | 需求规格与 SDD 生成提示词摘要（组件定位、DFX、核心能力、EARS 验收句式） | 摘要性质，无密钥 |
| `prompts/coding.md` | 编码实现提示词摘要（分层、先检索后生成、引用校验、目录与数据契约） | 摘要性质，无密钥 |
| `prompts/acceptance-fix.md` | 验收修复提示词摘要（T26–T35：维度检索/摘句、MCP、证据与文档） | 摘要性质，无密钥 |

### 3.7.2 `evidence/codearts-usage.md` 会话时间线

按时间顺序记录本次 CodeArts 会话**实际动作**，不编造模型/工具记录、不写任何密钥。建议条目：创建项目 → 生成 `spec.md`/`tasks.md`/`design.md` → 实现后端与前端代码 → 运行 56 项测试 → 修复意图识别 → 构建 5 篇真实索引（83 页 / 243 chunks）→ 生成三条 trace → 本轮验收修复（T26–T35）。每条尽量标注对应产物路径，便于核对。

## 3.8 `docs` 与 `README` 更新方案（T33 / T34 / spec 14.5 / A8 / A9）

### 3.8.1 `docs/test-report.md`

- 删除"pypdf 未安装 / 跳过 1 项 / 演示数据"等旧结论。
- 写入真实数据：`56/56 通过`（含真实 PDF 解析用例，`pypdf` 已安装不再 skip）；5 篇 PDF、83 页、243 chunks；真实 trace 引用数量（qa 3 / card 5 / compare 15）；API 冒烟结果（`/api/health` 返回 `paper_count=5`、`chunk_count=243`）；环境（Python 3.13.9 / pypdf）。

### 3.8.2 `docs/acceptance-evidence.md`

- A1–A11 全部按真实产物给**最终结论**：A1 = 真实 243 chunks；A2/A3/A4 指向真实 trace 且质量抽查通过；A5 = `mcp_server.py` + `evidence/mcp-call.json`；A7 = traces 已提交（依据 3.5 修正）；A8 = `prompts/`、`evidence/`、56/56 测试；A9 = README 三入口（函数/REST/MCP）；A10 = `.gitignore`/纯文本 DOM/`config.json` 忽略；A11 = 无 Key 四能力可用。
- 删除"部分满足 / 演示索引 chunk_count=10"旧记录。

### 3.8.3 `README.md`

补充：MCP 真实启动与调用命令（`python mcp_server.py` 的 stdio 用法及客户端配置）、`evidence/` 与 `prompts/` 目录说明、真实索引与 trace 的验收命令（`build_index.py` / `generate_traces.py` / `check_mcp.py` / `unittest`），确保新用户零依赖从零启动；全文不含任何 API Key。

## 3.9 端到端验证方案（T35 / spec 14.6 / A1–A11）

| 步骤 | 命令 | 期望结果 / 判据 |
| --- | --- | --- |
| 单元与能力测试 | `python -m unittest discover -s tests -v` | `56/56` 全部通过（无 skip） |
| 真实索引构建 | `python scripts/build_index.py` | 5 篇 / 83 页 / 243 chunks，chunk 五字段完整，幂等 |
| 真实 trace 生成 | `python scripts/generate_traces.py` | 生成 qa/card/compare 三条真实 trace，citation 的 `chunk_id` 均可在 `index.json` 回溯 |
| MCP 自检 | `python scripts/check_mcp.py` | 成功执行并生成 `evidence/mcp-call.json`（含三类请求摘要与 `redacted:true`） |
| 质量抽查 | 人工逐字段/逐格核对 | 速读卡五字段与对比表单元格语义一致、为完整句、无截断/错配；占位文案正确 |

`generate_traces.py` 行为约束（T35 红线）：检测到真实 `data/index/index.json`（243 chunks）时**必须使用真实索引**生成 trace；仅当索引缺失时提示先运行 `build_index.py`，**不得用演示/mock 数据覆盖真实索引**。全程不改 `papers/pdf/`、不联网、不提交 Key；结果与遗留问题如实汇报。

## 3.10 验收修复追溯矩阵

| 验收 | spec 14 节 | 任务 | 设计小节 | 主要文件 / 产物 |
| --- | --- | --- | --- | --- |
| A1 | 14.6 | T28 / T35 | 3.5 / 3.9 | `data/index/index.json`（5 篇 / 83 页 / 243 chunks）、`scripts/build_index.py` |
| A3 | 14.1 | T26 | 3.2 / 3.3 | `backend/retrieval/dimension.py`、`capabilities/card.py`、`tests/test_card.py`、真实 `traces/card_trace.json` |
| A4 | 14.2 | T27 | 3.2 / 3.4 | `capabilities/compare.py`、`tests/test_compare.py`、真实 `traces/compare_trace.json` |
| A5 | 14.4 | T29 / T30 | 3.6 | `mcp_server.py`、`mcp_settings.example.json`、`scripts/check_mcp.py`、`evidence/mcp-call.json` |
| A7 | 14.3 | T28 | 3.5 | `.gitignore`、`traces/*.json`、`traces/runs/*.json` |
| A8 | 14.5 | T31 / T32 / T33 | 3.7 / 3.8 | `prompts/*`、`evidence/codearts-usage.md`、`docs/test-report.md`、`docs/acceptance-evidence.md` |
| A9 | 14.5 | T34 | 3.8 | `README.md` |
| A10 / A11 | 14.6 | T30 / T35 | 3.6 / 3.9 | 脱敏调用记录、`test_llm.py`、全量测试 |

---

## 设计结论

1. **架构**：六层单向依赖，能力层互不耦合，编排层是唯一调度点。
2. **正确性**：所有事实性输出必须经过"检索 → 证据绑定 → 引用校验"，引用不可伪造。
3. **可用性**：offline 为默认路径，online 失败自动降级，四项核心能力在无 Key 时全部可用。
4. **可追溯**：每请求一条 trace，引用可由 `chunk_id` 反查原文。
5. **可落地**：目录、接口、任务编号与 `spec.md`、`tasks.md` 一一对应，可直接进入实现阶段。

**本轮验收修复增量结论（对应第三章 / spec 14 / T26–T35）**：

6. **质量与复用统一**：速读卡与对比表共用 `backend/retrieval/dimension.py` 的维度词表、完整句摘句与维度一致性校验，从机制上保证"论文 × 维度"双重一致、完整句输出、去截断/连字/空白与占位统一，避免两能力规则分叉。
7. **交付完整、可验收**：`.gitignore` 仅忽略临时物并保留真实索引与 trace；提供可实际启动的 stdio MCP server 及脱敏调用记录；补齐 `prompts/`、`evidence/`、`docs/` 与 `README` 的真实数据与最终结论；端到端验证以 56/56、5 篇 / 83 页 / 243 chunks 为基线，全程不改 PDF、不联网、不提交 Key、不以演示数据覆盖真实索引。
---

# 4. 第三轮 UI 迭代设计（证据优先工作台）

对应 `spec.md` 第 15 章 / A12，保持原生零构建前端与既有 REST 契约，不新增网络请求。

## 4.1 health 扩展字段（A12-1）

`GET /api/health`（`backend/api/handlers.py::handle_health`）在既有字段基础上增加：

- `page_count`：`len({(chunk["paper_id"], chunk["page"]) for chunk in index.chunks})`，按论文+页码去重。
- `trace_count`：`len(list(Path(config.paths.traces_dir).glob("*_trace.json")))`，读取失败回退 0。
- `skills_count`：常量 2（两个项目级 Skill）。
- `mcp_tool`：常量 `"query_paper_metadata"`（本地 MCP server 已实现）。

真实环境口径：5 篇 / 83 页 / 243 chunks / trace_count≥3。

## 4.2 响应附带 retrieval_hits（供证据索引，不新增请求）

编排层 `Orchestrator._finalize` 在响应信封增加 `retrieval_hits`（成功/失败均带，默认 `[]`），使前端可据 `chunk_id` 关联检索分数；其余字段（`ok/data/error/trace_id`）不变，向后兼容。

## 4.3 前端证据抽屉（A12-2）

- **DOM**（`frontend/index.html`）：`#dashboard` 指标带；`#evidence-overlay` 遮罩 + `#evidence-drawer`（`role="dialog"`、`aria-modal="true"`、`aria-labelledby="drawer-title"`、`aria-hidden` 切换）；`#drawer-close`、`#drawer-copy`、`#drawer-copied`；元信息 `#drawer-paper/page/chunk/score` 与 `#drawer-snippet`。
- **证据索引**（`frontend/app.js::buildEvidenceIndex`）：从响应的 `citations` / `evidence`（card） / `cells[].source`（compare）聚合，并用 `retrieval_hits` 建 `chunk_id -> score` 映射；存 `state.evidence`。
- **引用按钮**：`citeBtn(c)` 用 `createElement('button')` + `textContent` 渲染「论文名 · 第N页 · chunk_id」，`click` 调 `openEvidence(c, btn)`。
- **打开/关闭**：`openEvidence` 填充抽屉、显示遮罩/抽屉、`document.body.classList.add('drawer-open')`（CSS `overflow:hidden` 锁滚动）、聚焦关闭按钮；`closeEvidence` 隐藏并 `lastFocus.focus()` 回归焦点；支持关闭按钮、遮罩点击、`Escape`。
- **复制**：`copyCurrentCitation` 生成 `${name}, p.${page}, ${chunk_id}`，优用 `navigator.clipboard.writeText`，失败回退 `textarea + execCommand`，显示「已复制」。
- **安全**：全程 `textContent` / `createElement`，无 `innerHTML`。

## 4.4 视觉令牌与布局（A12-3）

- 颜色令牌：`--ink` 深蓝、`--accent/--accent-strong` 蓝、`--ok/--ok-bg` 青绿、`--warn-bg/--warn-ink` 琥珀；圆角统一 `--radius: 8px`；8px 间距体系。
- 仪表盘：单条 `.dashboard` 网格（gap 1px 形成分隔线，非卡片堆叠）；桌面 6 列、移动端 2 列。
- tabs：segmented（`.tabs` 背景容器 + `.tab.active` 白底）。
- 对比表：`.table-scroll` 横向滚动；`thead th` sticky 顶部、`tbody th` sticky 左侧、行 hover；引用按钮 `.cite-btn` 浅青灰背景 + 下划线 + `:focus-visible` 焦点环。
- 移动端：`.drawer` 底部弹出（`max-height:70vh`、顶部圆角）；表格横向滚动不使页面整体溢出；触控尺寸 `min-height` 40/28px。

## 4.5 测试与追溯（A12-4）

- `tests/test_api.py::test_health_fields`：断言 `page_count`、`trace_count≥3`、`skills_count=2`、`mcp_tool`、`chunk_count`。
- `tests/test_frontend_contract.py`：静态读取 `index.html`/`app.js`，断言 `#dashboard` 与 6 个指标、抽屉 `role="dialog"/aria-modal/aria-labelledby`、`drawer-close/drawer-copy/evidence-overlay`、`openEvidence/closeEvidence/buildEvidenceIndex/copyCurrentCitation`、`Escape`、`drawer-open`、无 `.innerHTML`、复制格式 `, p.`。
- 追溯：A12-1→4.1；A12-2→4.2/4.3；A12-3→4.4；A12-4→4.5。
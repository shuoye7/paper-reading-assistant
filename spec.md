# 文献阅读与整理助手（Paper Reading & Organization Assistant）需求规格说明书

| 项 | 内容 |
| --- | --- |
| 文档类型 | 需求规格（Spec） |
| 研究主题 | 检索增强生成（Retrieval-Augmented Generation, RAG） |
| 目标语料 | 5 篇论文 PDF：DPR(arXiv:2004.04906)、FiD(2007.01282)、RAG(2005.11401)、REALM(2002.08909)、Atlas(2208.03299) |
| 文档状态 | 待用户评审 |
| 编写原则 | 只描述「做什么（What）」，不描述「怎么做（How）」；所有验收条件采用 EARS 句式 |

> 说明：本文档不涉及数据库表结构、算法实现、类继承等实现细节。目录与数据契约、JSON 字段属于用户显式要求的对外数据约定，用于前后端与工具间的接口对齐。

---

# 1. 组件定位

## 1.1 核心职责

本组件负责对同一研究主题（RAG）的 5 篇学术论文 PDF 进行解析、检索与结构化整理，实现可溯源的概念问答、速读卡、横向对比与元数据查询。

## 1.2 核心输入

1. **用户自然语言问题**：来自前端或脚本的问答、速读卡、对比、元数据请求。
2. **论文 PDF 文件**：本地 `papers/pdf/` 目录下的 5 篇 PDF，来源为研究者预先下载放置。
3. **论文元数据目录**：本地 `papers/catalog.json`，包含标题、作者、年份、出版物、arXiv 号、PDF 路径。
4. **可选大模型配置**：来自被忽略的 `config.json`（OpenAI 兼容），缺省时进入 offline 模式。
5. **HTTP REST 请求**：前端页面或命令行脚本发起的 HTTP 调用。

## 1.3 核心输出

1. **带出处问答答案**：回答正文 + 每条事实性结论附带的（论文名、页码、chunk_id、可回看片段）。
2. **结构化速读卡**：研究问题 / 方法 / 数据 / 主要结论 / 局限，并附证据页码。
3. **横向对比表**：2–5 篇论文在方法、数据集、评价指标、主要结论、局限维度的对比，每单元格带来源页。
4. **元数据查询结果**：标题、作者、年份、出版物、PDF 路径。
5. **trace JSON 记录**：输入、意图、能力、检索命中、引用、输出、终止原因、耗时、错误。
6. **REST JSON 响应**：统一结构 `{ok, data, error, trace_id}`。

## 1.4 职责边界

**本组件不负责（明确不做）**：

1. **不生成论文正文、不改写原文**：只做摘录、检索与结构化整理，禁止虚构或续写论文内容。
2. **不接入网络搜索或爬虫**：元数据只从本地 `catalog.json` 获取，不做外部检索。
3. **不做多 Agent 协作**：流程固定为单 Agent。
4. **不做模型微调**：仅在配置了大模型时调用其推理接口，不改模型参数。
5. **一次最多处理 10 篇**：超过上限的请求必须拒绝。
6. **不托管公网服务**：仅本地启动，不做鉴权体系与多租户隔离。
7. **不做论文推荐/自动下载**：PDF 由用户自行准备。

---

# 2. 领域术语

**论文（Paper）**
: 一篇归属于本研究主题（RAG）的学术文献，以 `paper_id` 唯一标识。

**paper_id**
: 论文的稳定短标识，取值限定于 `dpr`、`fid`、`rag`、`realm`、`atlas` 五个之一。
: 备注：与 arXiv 号一一对应，是索引、检索、引用的主键。

**页码（page）**
: PDF 的物理页序号，从 1 开始计数。
: 备注：引用回溯以物理页为准，不使用印刷页码。

**片段（chunk）**
: 从某一论文某一页切分出的连续文本单元，是检索与引用的最小粒度。

**chunk_id**
: 片段唯一标识，格式为 `{paper_id}:p{page}:c{index}`，可据其回溯到论文与页码。

**检索（Retrieval）**
: 根据用户问题，从已建索引中按相关度返回若干片段的本地过程。

**出处 / 引用（Citation）**
: 支撑某条结论的最小证据，必须包含论文名、页码与 chunk_id。

**速读卡（Quick-Read Card）**
: 针对单篇论文，按固定五字段（研究问题/方法/数据/主要结论/局限）产出的结构化摘要。

**对比表（Comparison Table）**
: 针对 2–5 篇论文，在多维度上并列展示并逐格标注来源的结构化结果。

**元数据（Metadata）**
: 论文的标题、作者、年份、出版物、arXiv 号、PDF 路径等书目信息。

**意图（Intent）**
: 单 Agent 根据用户输入判定出的任务类别，取值 `qa`/`card`/`compare`/`metadata`/`unsupported`。

**能力（Capability）**
: 与意图对应的执行单元，负责完成具体业务任务。

**trace**
: 一次请求的完整可复现执行记录，含输入、意图、能力、检索命中、引用、输出、终止原因、耗时与错误。

**mock / offline 模式**
: 在未配置大模型 API Key 时，使用本地检索结果与模板化整理即可完成核心功能；不依赖任何外部网络。

---

# 3. 角色与边界

## 3.1 核心角色

1. **研究者 / 学生**：提出关于论文的问题，生成速读卡，横向对比多篇论文，查询书目元数据。
2. **维护者 / 开发者**：准备 PDF 与目录、构建索引、运行测试、生成与查看 trace、本地启动服务。

## 3.2 外部系统

1. **本地文件系统**：提供 PDF 文件、`papers/catalog.json`、`config.json`，并承载索引/切分/trace 等输出文件。
2. **可选大模型 API**：OpenAI 兼容推理接口（如已配置 Key）；offline 模式下不参与。

## 3.3 交互上下文

```plantuml
@startuml
left to right direction
actor "研究者 / 学生" as User
actor "维护者 / 开发者" as Dev
rectangle "文献阅读与整理助手" as App {
}
cloud "可选大模型 API" as LLM
database "本地文件系统\n(PDF / catalog.json / config.json / trace)" as FS

User --> App : 提问 / 速读卡 / 对比 / 元数据请求
App --> User : 带出处答案 / 卡片 / 对比表 / 元数据
Dev --> App : 建索引 / 启动 / 测试 / 查 trace
App --> FS : 读取 PDF、catalog、config；写入索引、trace
App ..> LLM : 可选：推理调用（offline 时不调用）
@enduml
```

---

# 4. DFX 约束

## 4.1 性能

1. **问答响应**：offline 本地检索模式下，单次问答从请求到响应 P95 ≤ 5 秒。
2. **速读卡/对比**：单次生成 P95 ≤ 8 秒（offline）。
3. **索引构建**：5 篇论文全量解析与建索引总耗时 ≤ 60 秒。
4. **单次处理规模**：单请求最多处理 10 篇论文，超出即拒绝。

## 4.2 可靠性

1. **无 Key 可用**：在没有任何大模型 API Key 的情况下，问答、速读卡、对比、元数据四项核心能力必须全部可用。
2. **引用真实性**：所有引用必须来自实际存在的 chunk；系统不得输出无法回溯的引用。
3. **可重建**：索引文件可由源 PDF 与 `catalog.json` 完整重建，重建为幂等操作。
4. **真实索引保护**：真实索引（5 篇、83 页、243 chunks）为交付基线，禁止用演示/mock 数据覆盖；索引可由源 PDF 重建，但不得修改源 PDF 文件。

## 4.3 安全性

1. **输入校验**：所有页面输入与 API 入参必须校验类型、长度、`paper_id` 白名单、页码范围。
2. **Prompt 注入防护**：用户输入中的指令性内容不得覆盖系统行为；问答只能基于检索片段作答。
3. **XSS 防护**：前端所有渲染必须使用纯文本 DOM（`textContent`），禁止将未经处理的字符串当 HTML 注入。
4. **密钥保护**：`config.json` 必须被 `.gitignore` 忽略，仓库内只提交 `config.example.json`；任何 trace、日志、README 不得包含 API Key。

## 4.4 可维护性

1. **trace 可追溯**：每次请求产出一条结构化 trace，字段完整。
2. **健康检查**：服务提供健康检查端点，返回服务与索引状态。
3. **日志规范**：关键操作（建索引、检索、能力执行、错误）输出结构化日志。

## 4.5 兼容性

1. **运行环境**：后端 Python 3.12，PDF 文本提取可用 `pypdf`；前端原生 HTML/CSS/JS，无构建步骤。
2. **接口兼容**：REST 响应采用稳定字段结构，新增字段不破坏旧调用方。
3. **数据迁移**：索引格式带 `schema_version`，升级时可重新生成。

---

# 5. 核心能力

## 5.1 概念问答（Question Answering）

### 5.1.1 业务规则

1. **先检索后回答**：系统必须先检索相关 PDF 片段，再基于片段组织回答，不得凭空作答。
   - 验收条件：当用户提出「某论文的实验设置/方法/数据/结论是什么」类问题时，系统应当先返回检索命中的片段，再给出基于片段的回答。
2. **事实性结论必须带出处**：每条事实性结论必须附带论文名、页码与 chunk_id。
   - 验收条件：当回答包含事实性陈述时，系统应当为该陈述附上至少一条 `{论文名, page, chunk_id}` 引用。
3. **引用不可伪造**：引用的 chunk_id、页码必须真实存在于索引中。
   - 验收条件：如果某结论无法在索引中找到支撑片段，则系统应当在回答中标注「未找到明确依据」，且不得编造引用。
4. **限定范围**：只回答与已索引论文相关的问题。
   - 验收条件：当问题与所有已索引论文无关时，系统应当返回「超出能力范围/无相关依据」，不进行猜测。
5. **禁止项**：禁止改写原文、禁止给出超出检索片段内容的事实。
   - 验收条件：当检索片段不足以支撑完整答案时，系统应当仅回答片段可支撑的部分并说明局限。

### 5.1.2 交互流程

```plantuml
@startuml
actor "研究者" as User
participant "文献阅读与整理助手" as App
User -> App : 提出问题
App -> App : 判定意图为 qa
App -> App : 检索相关片段
App -> App : 基于片段组织答案并附引用
App --> User : 答案 + 论文名/页码/chunk_id
@enduml
```

### 5.1.3 异常场景

1. **问题为空或超长**
   - 触发条件：问题为空、仅空白或超过长度上限（2000 字符）。
   - 系统行为：拒绝处理。
   - 用户感知：`E_INPUT_INVALID`「问题不能为空或超长」。
2. **无检索命中**
   - 触发条件：检索返回 0 条片段。
   - 系统行为：不生成事实性答案，返回无依据提示。
   - 用户感知：`E_NO_EVIDENCE`「未找到可回溯依据」。
3. **检索片段不足**
   - 触发条件：命中片段相关度不足或无法支撑问题。
   - 系统行为：给出部分答案并显式声明依据有限。
   - 用户感知：正常返回，附「依据有限」提示。
4. **外部模型失败（online 模式）**
   - 触发条件：已配置大模型但调用超时或报错。
   - 系统行为：降级到 offline 模板化回答并记录错误到 trace。
   - 用户感知：正常返回，`warning` 字段说明已降级。

## 5.2 速读卡（Quick-Read Card）

### 5.2.1 业务规则

1. **单篇固定五字段**：速读卡必须包含「研究问题 / 方法 / 数据 / 主要结论 / 局限」五个字段。
   - 验收条件：当用户请求某单篇论文的速读卡时，系统应当返回全部五个字段，缺一不可。
2. **字段齐全且非空**：每个字段必须有内容；无法提取时标注「未在检索片段中找到可靠依据」，而非留空。
   - 验收条件：如果某字段在检索片段中无依据，则系统应当标注「未在检索片段中找到可靠依据」。
3. **证据页码**：卡片必须附证据页码，标明各字段依据的页码。
   - 验收条件：当生成速读卡时，系统应当至少为每个有内容的字段提供页码引用。
4. **限定单篇**：一次速读卡只针对一篇论文。
   - 验收条件：当请求包含多篇论文时，系统应当要求指定单篇或改走对比能力。
5. **维度专属检索语义**：五个字段必须各自采用与其语义匹配的检索规则——研究问题聚焦「problem / question / challenge」，方法聚焦「propose / model / encoder / retriever / 训练方法」，数据聚焦「dataset / training / dev / test / benchmark / corpus」，主要结论聚焦「results / conclusion / improve / outperform / achieve」，局限聚焦「limitation / future work / not / only」。
   - 验收条件：当为某字段检索证据时，系统应当使用该字段的语义词/规则检索，使命中片段在主题上与该字段一致，禁止把其他维度的片段填入本字段。
6. **完整句摘句**：每个字段的正文必须优先取自完整句子；必须去掉句首被截断的半句、合并多余空白、修复 PDF 连字（如 ﬁ/ﬂ）。
   - 验收条件：当摘取证据句时，系统应当去除句首截断残句、规整空白、还原连字，输出以完整句为单位，不得出现「ectors.」「been used as…」等与字段无关的截断碎片。
7. **证据页与 chunk 一致且不伪造**：每个字段的 evidence 必须带有与该字段内容一致的页与 chunk_id，且能在索引中回溯。
   - 验收条件：当某字段有内容时，其 evidence 的 page 与 chunk_id 应当与索引中真实片段一致；若找不到可靠依据，系统应当明确标注「未在检索片段中找到可靠依据」，不得编造。
8. **质量抽查**：速读卡须通过字段—证据一致性抽查，不得出现跨维度错配或与字段无关的片段。
   - 验收条件：对抽查样本逐字段比对正文与 evidence 片段，所有字段均与自身语义一致方为通过。

### 5.2.2 交互流程

```plantuml
@startuml
actor "研究者" as User
participant "文献阅读与整理助手" as App
User -> App : 请求某论文速读卡
App -> App : 校验 paper_id
App -> App : 按字段检索对应片段
App -> App : 组装五字段卡片 + 页码
App --> User : 结构化速读卡
@enduml
```

### 5.2.3 异常场景

1. **paper_id 非法**
   - 触发条件：`paper_id` 不在白名单内。
   - 系统行为：拒绝。
   - 用户感知：`E_UNKNOWN_PAPER`「未知论文标识」。
2. **论文未建索引**
   - 触发条件：论文已登记但索引缺失。
   - 系统行为：提示先构建索引。
   - 用户感知：`E_NOT_INDEXED`「该论文尚未建立索引」。
3. **某字段无依据**
   - 触发条件：检索未命中该字段相关片段。
   - 系统行为：标注「未在检索片段中找到可靠依据」，其余字段正常。
   - 用户感知：卡片对应字段显示占位说明。

## 5.3 横向对比（Compare）

### 5.3.1 业务规则

1. **篇数约束**：对比支持 2–5 篇论文。
   - 验收条件：当选择 2–5 篇论文时，系统应当生成对比表；当少于 2 篇或多于 5 篇时，系统应当拒绝并提示篇数范围。
2. **固定维度**：对比须覆盖「方法 / 数据集 / 评价指标 / 主要结论 / 局限」五个维度。
   - 验收条件：当生成对比表时，系统应当为每个维度、每篇论文给出单元格内容。
3. **逐格来源**：每个单元格必须引用来源页。
   - 验收条件：当生成某单元格内容时，系统应当为该单元格附上 `{论文名, page, chunk_id}` 来源。
4. **禁止项**：禁止用一篇论文的信息填充另一篇论文的单元格。
   - 验收条件：当某论文某维度无依据时，系统应当在该单元格标注「未找到依据」，不得跨论文借用。
5. **单元格双重一致（复用维度检索与摘句）**：每个单元格的内容必须同时与「对应论文」和「对应维度」一致，须复用速读卡同款的维度专属检索与摘句逻辑，确保单元格文本与来源片段同属该论文且符合该维度语义。
   - 验收条件：当生成任一单元格时，其文本与 source 片段应当属于该论文并符合该维度语义；抽查「方法 / 数据集 / 局限」等单元格不得出现明显错配句子。
6. **缺证据留空并说明、禁止跨字段借用**：当某论文某维度缺可靠证据时，单元格应留空并明确说明「未找到依据」，禁止从同一论文的其他维度或其他论文借用内容。
   - 验收条件：当某单元格无可靠证据时，系统应当留空并标注说明，不得填入其他维度或其他论文的句子。

### 5.3.2 交互流程

```plantuml
@startuml
actor "研究者" as User
participant "文献阅读与整理助手" as App
User -> App : 选择 2-5 篇论文请求对比
App -> App : 校验篇数与 paper_id
App -> App : 按维度分别检索各论文片段
App -> App : 组装对比表 + 每格来源
App --> User : 对比表
@enduml
```

### 5.3.3 异常场景

1. **篇数越界**
   - 触发条件：论文数 <2 或 >5。
   - 系统行为：拒绝。
   - 用户感知：`E_COMPARE_RANGE`「对比需要 2–5 篇论文」。
2. **含未知论文**
   - 触发条件：包含不在白名单的 paper_id。
   - 系统行为：拒绝并列出非法项。
   - 用户感知：`E_UNKNOWN_PAPER`。
3. **某格无依据**
   - 触发条件：某论文某维度检索为空。
   - 系统行为：该格标注「未找到依据」，其余正常。
   - 用户感知：表格中对应格显示占位说明。

## 5.4 元数据查询（Metadata）

### 5.4.1 业务规则

1. **本地目录为唯一来源**：元数据只从 `papers/catalog.json` 读取，禁止联网。
   - 验收条件：当查询元数据时，系统应当仅返回 `catalog.json` 中登记的信息。
2. **返回字段完整**：必须返回标题、作者、年份、出版物、PDF 路径。
   - 验收条件：当查询某 `paper_id` 时，系统应当返回上述五个字段（arXiv 号可作为附加字段）。
3. **支持列表与单查**：支持列出全部论文与按 `paper_id` 单查。
   - 验收条件：当未指定 `paper_id` 时，系统应当返回全部论文元数据列表。
4. **可独立调用**：该能力须通过一个可调用的 MCP/工具独立暴露，不依赖其他能力。
   - 验收条件：当单独调用元数据工具时，系统应当无需触发检索即可返回结果。
5. **真实可启动的 MCP server**：必须以标准库实现一个可通过 stdio JSON-RPC 实际启动与调用的 MCP server，支持 `initialize`、`tools/list`、`tools/call` 三类请求，暴露工具 `query_paper_metadata`（参数 `paper_id` 可选），并复用本地元数据工具实现。
   - 验收条件：当以 stdio 方式启动该 server 并依次发送 `initialize`、`tools/list`、`tools/call` 请求时，系统应当分别返回协议信息、工具清单与元数据结果，且调用过程不触达检索或大模型。
6. **调用记录留痕**：必须实际调用一次 MCP server，并将脱敏后的调用记录写入 `evidence/mcp-call.json`（不得包含任何 API Key 或密钥）。
   - 验收条件：当执行 MCP 自检脚本后，`evidence/mcp-call.json` 应当存在且含 `initialize`/`tools/list`/`tools/call` 的请求—响应摘要与脱敏标记。

### 5.4.2 交互流程

```plantuml
@startuml
actor "研究者/工具调用方" as User
participant "文献阅读与整理助手" as App
database "catalog.json" as FS
User -> App : 元数据查询(可选 paper_id)
App -> FS : 读取目录
FS --> App : 元数据记录
App --> User : 标题/作者/年份/出版物/PDF路径
@enduml
```

### 5.4.3 异常场景

1. **未知 paper_id**
   - 触发条件：查询的 `paper_id` 不在目录中。
   - 系统行为：返回空并提示。
   - 用户感知：`E_UNKNOWN_PAPER`。
2. **目录文件缺失或格式错误**
   - 触发条件：`catalog.json` 不存在或无法解析。
   - 系统行为：返回错误并记录日志。
   - 用户感知：`E_CATALOG_ERROR`「元数据目录不可用」。

## 5.5 单 Agent 意图路由与兜底（Agent Orchestration）

### 5.5.1 业务规则

1. **固定流程**：单 Agent 必须按「判意图 → 选能力 → 执行 → 终止 → 兜底」顺序执行。
   - 验收条件：当收到任意请求时，系统应当先判定意图，再分派到 qa/card/compare/metadata/unsupported 之一。
2. **意图取值封闭**：意图只能为 `qa`、`card`、`compare`、`metadata`、`unsupported`。
   - 验收条件：当无法明确归类时，系统应当归类为 `unsupported`。
3. **越界拒答**：超出能力边界时明确拒答，不编造。
   - 验收条件：当请求超出边界（如要求写论文、联网搜索、处理超过 10 篇）时，系统应当返回 `unsupported` 并说明原因。
4. **每次请求留痕**：每次请求必须写入一条 trace。
   - 验收条件：当任意请求结束时，系统应当产出一条含完整字段的 trace。

### 5.5.2 交互流程

```plantuml
@startuml
actor "研究者" as User
participant "单 Agent" as Agent
participant "能力执行" as Cap
User -> Agent : 请求
Agent -> Agent : 判意图
Agent -> Cap : 选能力并执行
Cap --> Agent : 结果 + 引用
Agent -> Agent : 终止判定
Agent --> User : 结果 或 兜底提示
Agent -> Agent : 写 trace
@enduml
```

### 5.5.3 异常场景

1. **意图不明**
   - 触发条件：输入无法归入四类。
   - 系统行为：走 `unsupported` 兜底。
   - 用户感知：`E_UNSUPPORTED`「暂不支持该请求」+ 可支持能力清单。
2. **能力执行异常**
   - 触发条件：能力内部抛出异常。
   - 系统行为：捕获并转为统一错误响应，trace 记录 `error`。
   - 用户感知：`E_INTERNAL`「处理失败」。
3. **超规模**
   - 触发条件：一次请求涉及 >10 篇论文。
   - 系统行为：拒绝。
   - 用户感知：`E_TOO_MANY_PAPERS`「一次最多处理 10 篇」。

## 5.6 索引构建（Ingestion & Indexing）

### 5.6.1 业务规则

1. **全量可解析**：5 篇目标论文 PDF 必须能被解析并建立索引。
   - 验收条件：当运行索引构建时，系统应当为每篇论文每页产出至少一个 chunk，并写入索引。
2. **索引字段完整**：每条索引记录必须保留 `paper_id`、`page`、`chunk_id`、`section`、`text`。
   - 验收条件：当索引构建完成时，每条 chunk 应当包含上述五个字段且非空（section 允许为空串但需存在）。
3. **页码可回溯**：chunk_id 必须能映射回正确的论文与页码。
   - 验收条件：当以任意 chunk_id 反查时，系统应当返回其所属 `paper_id` 与 `page`。
4. **幂等**：重复构建应覆盖而非累加。
   - 验收条件：当重复运行索引构建时，索引条目数量应当保持一致。

### 5.6.2 交互流程

```plantuml
@startuml
actor "维护者" as Dev
participant "文献阅读与整理助手" as App
database "PDF + catalog.json" as FS
Dev -> App : 触发建索引
App -> FS : 读取 PDF 与目录
App -> App : 解析 / 切分 / 建索引
App -> FS : 写入索引文件
App --> Dev : 构建报告(篇数/页数/chunk 数)
@enduml
```

### 5.6.3 异常场景

1. **PDF 缺失**
   - 触发条件：目录登记的 PDF 文件不存在。
   - 系统行为：跳过该篇并记录警告，其余继续。
   - 用户感知：构建报告列出失败项。
2. **PDF 无法解析**
   - 触发条件：PDF 损坏或无文本层（如纯扫描件）。
   - 系统行为：跳过该篇并记录。
   - 用户感知：构建报告标注“无法提取文本”。
3. **目录缺失**
   - 触发条件：`catalog.json` 不存在。
   - 系统行为：中止并报错。
   - 用户感知：`E_CATALOG_ERROR`。

---

# 6. 数据约束

## 6.1 论文（Paper）

1. **paper_id**：必填，必须属于 `{dpr, fid, rag, realm, atlas}` 白名单。
2. **title**：必填，非空字符串。
3. **authors**：必填，字符串数组，至少 1 项。
4. **year**：必填，整数，范围 1990–2100。
5. **venue**：必填，字符串（如会议/期刊名）。
6. **arxiv_id**：必填，形如 `XXXX.XXXXX`。
7. **pdf_path**：必填，相对项目根目录的路径。

## 6.2 片段（Chunk）

1. **chunk_id**：必填，格式 `{paper_id}:p{page}:c{index}`，全库唯一。
2. **paper_id**：必填，外键到 Paper。
3. **page**：必填，正整数，从 1 起。
4. **section**：必填字段（可为空串），标识所属章节标题。
5. **text**：必填，非空字符串，长度建议 ≤ 2000 字符。

## 6.3 引用（Citation）

1. **paper_id**：必填，必须存在于索引。
2. **paper_name**：必填，论文显示名。
3. **page**：必填，正整数，且与 chunk 实际页码一致。
4. **chunk_id**：必填，必须存在于索引。
5. **snippet**：必填，被引用的原文片段（截断）。

## 6.4 速读卡（QuickReadCard）

1. **paper_id**：必填。
2. **research_question / method / data / main_findings / limitations**：五个必填字段，非空或显式占位「未在检索片段中找到可靠依据」。
3. **evidence**：必填，字段到引用列表的映射，至少每个有内容的字段有页码。
4. **evidence 一致性**：每个有内容字段的 evidence 必须包含与正文一致的 `page` 与 `chunk_id`，且可在索引中回溯；正文必须为完整句、语义与字段一致。

## 6.5 对比表（ComparisonTable）

1. **papers**：必填，长度 2–5 的 paper_id 数组。
2. **dimensions**：必填，固定为「方法/数据集/评价指标/主要结论/局限」。
3. **cells**：必填，二维结构（维度 × 论文），每格含 `text` 与 `source`（引用）。
4. **缺失单元格**：允许内容为「未找到依据」，但不得跨论文借用。
5. **单元格归属一致性**：每个单元格的 `text` 与 `source` 必须属于同一篇论文且符合对应维度语义，禁止跨字段（同一论文不同维度）或跨论文借用。

## 6.6 trace（TraceRecord）— 详见第 10 章

---

# 7. 目录与数据契约

## 7.1 目录结构约定

```text
paper-reading-assistant/
├── README.md
├── requirements.txt              # 仅 pypdf
├── .gitignore                    # 忽略 config.json、运行临时文件、__pycache__、.venv；保留 data/index/index.json 与 traces/*.json、traces/runs/*.json（须提交）
├── config.example.json           # 配置示例（不含真实 Key）
├── mcp_server.py                 # 标准库 stdio JSON-RPC MCP server（initialize/tools/list/tools/call）
├── mcp_settings.example.json     # MCP 配置示例（不含真实 Key）
├── papers/
│   ├── catalog.json              # 元数据目录
│   └── pdf/                       # 5 篇 PDF 放置处
├── backend/
│   ├── server.py                  # 标准库 http.server REST 服务
│   ├── config.py                  # 读取 config.json / example
│   ├── api/ (routes.py, handlers.py, validation.py)
│   ├── ingest/ (pdf_parser.py, chunker.py, indexer.py)
│   ├── retrieval/ (retriever.py)
│   ├── agent/ (orchestrator.py, intent.py, capabilities.py)
│   ├── capabilities/ (qa.py, card.py, compare.py, metadata.py)
│   ├── llm/ (client.py, mock.py)
│   ├── tools/ (metadata_tool.py)   # MCP/可调用元数据工具
│   └── trace/ (tracer.py)
├── data/
│   ├── index/index.json
│   └── chunks/                     # 可选中间产物
├── traces/
│   ├── qa_trace.json
│   ├── card_trace.json
│   └── compare_trace.json
├── frontend/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── mock-data.js
├── skills/
│   ├── paper-quick-read/SKILL.md
│   └── paper-compare/SKILL.md
├── tests/ (test_*.py)
├── scripts/ (build_index.py, generate_traces.py, check_mcp.py)
├── prompts/                      # 本轮实际使用的开发提示词摘要（spec/SDD、编码实现、验收修复）
│   ├── spec-sdd.md
│   ├── coding.md
│   └── acceptance-fix.md
├── evidence/                     # 本轮真实验收证据
│   ├── mcp-call.json             # 脱敏 MCP 调用记录
│   └── codearts-usage.md         # CodeArts 会话动作时间线记录
└── docs/ (test-report.md, acceptance-evidence.md)
```

## 7.2 `papers/catalog.json` 契约

```json
{
  "schema_version": 1,
  "papers": [
    {
      "paper_id": "dpr",
      "title": "Dense Passage Retrieval for Open-Domain Question Answering",
      "authors": ["Vladimir Karpukhin", "Barlas Oguz", "Sewon Min", "..."],
      "year": 2020,
      "venue": "EMNLP 2020",
      "arxiv_id": "2004.04906",
      "pdf_path": "papers/pdf/2004.04906.pdf"
    },
    { "paper_id": "fid",   "arxiv_id": "2007.01282", "title": "Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering", "year": 2021 },
    { "paper_id": "rag",   "arxiv_id": "2005.11401", "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks", "year": 2020 },
    { "paper_id": "realm", "arxiv_id": "2002.08909", "title": "REALM: Retrieval-Augmented Language Model Pre-Training", "year": 2020 },
    { "paper_id": "atlas", "arxiv_id": "2208.03299", "title": "Atlas: Few-shot Learning with Retrieval Augmented Language Models", "year": 2022 }
  ]
}
```

## 7.3 `data/index/index.json` 契约

```json
{
  "schema_version": 1,
  "built_at": "2026-12-02T10:00:00Z",
  "papers": ["dpr", "fid", "rag", "realm", "atlas"],
  "stats": { "paper_count": 5, "page_count": 0, "chunk_count": 0 },
  "chunks": [
    {
      "chunk_id": "dpr:p3:c0",
      "paper_id": "dpr",
      "page": 3,
      "section": "3. Dense Passage Retriever",
      "text": "..."
    }
  ]
}
```

## 7.4 REST 接口契约（摘要）

| 方法 | 路径 | 说明 | 请求体 |
| --- | --- | --- | --- |
| GET | `/api/health` | 健康检查 | 无 |
| GET | `/api/papers` | 列出已索引论文 | 无 |
| POST | `/api/agent` | 统一入口（判意图） | `{query, paper_ids?, mode?}` |
| POST | `/api/qa` | 概念问答 | `{query, paper_ids?}` |
| POST | `/api/card` | 速读卡 | `{paper_id}` |
| POST | `/api/compare` | 对比 | `{paper_ids: [2..5]}` |
| GET | `/api/metadata` | 元数据（可带 paper_id） | 查询参数 `paper_id?` |

统一响应：`{ "ok": true, "data": {...}, "error": null, "trace_id": "..." }`

---

# 8. Skills 约定

项目级 Skill 位于 `skills/` 下，采用 `SKILL.md`，必须包含以下小节：

1. **触发条件（When to use）**：描述何种用户意图/关键词触发该 Skill。
2. **输入（Inputs）**：所需参数与取值范围（如 `paper_id`、`paper_ids`）。
3. **步骤（Steps）**：编号执行步骤（调用哪个能力/工具、如何检索、如何引用）。
4. **输出模板（Output Template）**：结构化输出格式（Markdown 模板）。
5. **引用要求（Citation Rules）**：必须附带论文名、页码、chunk_id。
6. **失败兜底（Fallback）**：无依据/越界时的处理方式，禁止编造。
7. **最小验收案例（Minimal Acceptance Example）**：至少一个可执行的示例输入与期望输出。

## 8.1 `skills/paper-quick-read/SKILL.md`

- 触发：需要单篇论文速读卡。
- 输入：`paper_id`。
- 输出：五字段速读卡 + 证据页码。
- 兜底：字段无依据标注「未在检索片段中找到可靠依据」。

## 8.2 `skills/paper-compare/SKILL.md`

- 触发：需要 2–5 篇论文横向对比。
- 输入：`paper_ids`（2–5 篇）。
- 输出：五维度对比表 + 每格来源。
- 兜底：篇数越界拒绝；单元格无依据标注「未找到依据」。

> 每个 Skill 被调用时必须产生可查询的“触发记录”（见 trace 中的 `skill` 字段）。

---

# 9. MCP 工具约定

## 9.1 元数据工具（metadata tool）

- **工具名**：`query_paper_metadata`
- **描述**：从本地 `papers/catalog.json` 查询论文元数据，不联网。
- **输入参数**：
  | 参数 | 类型 | 必填 | 说明 |
  | --- | --- | --- | --- |
  | `paper_id` | string | 否 | 指定论文；缺省返回全部 |
- **输出**：`{ok, data: [ {paper_id,title,authors,year,venue,arxiv_id,pdf_path} ], error}`
- **特性**：可独立调用，不依赖检索/大模型。
- **错误**：`E_UNKNOWN_PAPER`、`E_CATALOG_ERROR`。

## 9.2 工具暴露方式

- 以 `backend/tools/metadata_tool.py` 实现，既可作为后端内部函数调用，也可通过 `/api/metadata` 或独立 MCP server 调用。
- **真实 MCP server**：必须提供 `mcp_server.py`（仅用 Python 标准库实现），通过 stdio 承载 JSON-RPC，至少支持 `initialize`、`tools/list`、`tools/call` 三个方法；暴露工具 `query_paper_metadata`，输入参数 `paper_id`（可选），并从 `metadata_tool` 复用查询逻辑。
- **配置示例**：必须提供 `mcp_settings.example.json`，示例中不得包含任何真实密钥。
- **自检与调用记录**：必须提供 `scripts/check_mcp.py`（或等价测试），实际以 stdio 启动 `mcp_server.py` 并调用一次 `query_paper_metadata`，将脱敏后的调用记录写入 `evidence/mcp-call.json`。
- **文档**：README 必须说明 MCP 的真实启动命令、配置方式与调用示例。

---

# 10. trace 结构

每条请求产出一条 JSON，字段如下：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `trace_id` | string | 唯一标识（UUID） |
| `timestamp` | string | ISO8601 时间 |
| `input` | object | 原始输入（query / paper_id(s) / mode） |
| `intent` | string | `qa`/`card`/`compare`/`metadata`/`unsupported` |
| `capability` | string | 实际执行的能力名 |
| `skill` | string/null | 触发的 Skill 名（如 `paper-quick-read`） |
| `retrieval_hits` | array | `{chunk_id, paper_id, page, score, snippet}` |
| `citations` | array | `{paper_id, paper_name, page, chunk_id, snippet}` |
| `output` | object | 结构化结果（答案/卡片/表/元数据） |
| `termination_reason` | string | `success`/`no_evidence`/`unsupported`/`error`/`out_of_range` |
| `duration_ms` | number | 耗时 |
| `error` | object/null | `{code, message}` |

**示例（问答 trace 摘要）**：

```json
{
  "trace_id": "b1f2...",
  "timestamp": "2026-12-02T10:00:00Z",
  "input": { "query": "DPR 的训练数据是什么？", "mode": "offline" },
  "intent": "qa",
  "capability": "qa",
  "skill": null,
  "retrieval_hits": [
    { "chunk_id": "dpr:p4:c1", "paper_id": "dpr", "page": 4, "score": 0.82, "snippet": "We use ..." }
  ],
  "citations": [
    { "paper_id": "dpr", "paper_name": "DPR", "page": 4, "chunk_id": "dpr:p4:c1", "snippet": "..." }
  ],
  "output": { "answer": "...", "citations": ["dpr:p4:c1"] },
  "termination_reason": "success",
  "duration_ms": 320,
  "error": null
}
```

至少需提供三条真实 trace：`traces/qa_trace.json`、`traces/card_trace.json`、`traces/compare_trace.json`，可由 `scripts/generate_traces.py` 重复生成。

---

# 11. 错误与兜底总览

| 错误码 | 场景 | 用户感知 | 兜底行为 |
| --- | --- | --- | --- |
| `E_INPUT_INVALID` | 输入为空/超长/类型错误 | 提示校验失败 | 拒绝处理 |
| `E_UNKNOWN_PAPER` | paper_id 不在白名单/目录 | 未知论文标识 | 拒绝 |
| `E_NOT_INDEXED` | 论文未建索引 | 尚未建立索引 | 提示先建索引 |
| `E_NO_EVIDENCE` | 检索无命中 | 未找到可回溯依据 | 不给事实性答案 |
| `E_COMPARE_RANGE` | 对比篇数越界 | 需要 2–5 篇 | 拒绝 |
| `E_TOO_MANY_PAPERS` | 超 10 篇 | 一次最多 10 篇 | 拒绝 |
| `E_UNSUPPORTED` | 意图越界 | 暂不支持 | 列出可支持能力 |
| `E_CATALOG_ERROR` | 目录缺失/损坏 | 元数据不可用 | 报错并记录 |
| `E_INTERNAL` | 未捕获异常 | 处理失败 | 记录 trace.error |

**通用兜底原则**：任何情况下不得编造引用或论文内容；缺依据时显式说明；外部模型失败时降级 offline。

---

# 12. 可验收标准

| 编号 | 验收项 | 判定标准 | 对应需求 |
| --- | --- | --- | --- |
| A1 | PDF 解析与索引 | 5 篇 RAG 主题 PDF 可被解析并建立真实索引（83 页、243 chunks），每条 chunk 含 paper_id/page/chunk_id/section/text | 5.6 / 7.3 / 14 |
| A2 | 问答可溯源 | 问答至少返回 1 条可回溯页码或片段；引用不存在时不伪造 | 5.1 |
| A3 | 速读卡齐全且高质量 | 五字段齐全、附证据页码；字段语义一致、完整句摘句、evidence 页与 chunk 一致、无可靠依据时标注占位 | 5.2 / 6.4 / 14 |
| A4 | 对比表 | 支持 2–5 篇并逐格带来源；单元格与论文/维度双重一致，缺证据留空且不跨字段/跨论文借用 | 5.3 / 6.5 / 14 |
| A5 | 元数据工具与 MCP | 可独立调用；真实 stdio MCP server 支持 initialize/tools/list/tools/call 且工具名 query_paper_metadata；有脱敏调用记录 | 5.4 / 9 / 14 |
| A6 | Skills | 两个 Skill 均有触发说明，并产生触发记录 | 8 |
| A7 | 真实 trace | 至少 3 条（问答/速读卡/对比）真实 trace 可重复生成、已提交且可配合索引回溯 | 10 / 14 |
| A8 | 测试与文档 | 自动化测试 56/56 通过，测试报告与验收证据已更新；含 prompts/ 与 evidence/ 交付物 | 4.4 / docs / 14 |
| A9 | README | 新用户可零依赖从零启动，含 MCP 真实启动/调用命令、evidence 目录、prompts 目录、真实索引与 trace 验收命令 | 4.5 / 14 |
| A10 | 安全 | 输入校验、prompt 注入防护、纯文本 DOM 渲染防 XSS、config.json 被忽略、不提交任何 API Key | 4.3 / 14 |
| A11 | offline 可用 | 无 API Key 时问答/卡片/对比/元数据均可用 | 4.2 |

---

# 13. 规格到代码对应表

| 需求项 | 主要对应文件 |
| --- | --- |
| REST 服务与路由 | `backend/server.py`、`backend/api/routes.py`、`backend/api/handlers.py` |
| 输入校验 / 注入防护 | `backend/api/validation.py` |
| 配置读取 | `backend/config.py`、`config.example.json` |
| PDF 解析 | `backend/ingest/pdf_parser.py` |
| 切分 | `backend/ingest/chunker.py` |
| 索引构建 | `backend/ingest/indexer.py`、`scripts/build_index.py` |
| 检索 | `backend/retrieval/retriever.py` |
| 概念问答 | `backend/capabilities/qa.py` |
| 速读卡 | `backend/capabilities/card.py` |
| 对比表 | `backend/capabilities/compare.py` |
| 元数据 | `backend/capabilities/metadata.py`、`backend/tools/metadata_tool.py` |
| 单 Agent 流程 | `backend/agent/orchestrator.py`、`backend/agent/intent.py`、`backend/agent/capabilities.py` |
| 大模型 / offline | `backend/llm/client.py`、`backend/llm/mock.py` |
| trace | `backend/trace/tracer.py`、`traces/*.json`、`scripts/generate_traces.py` |
| Skill 1 | `skills/paper-quick-read/SKILL.md` |
| Skill 2 | `skills/paper-compare/SKILL.md` |
| 前端 | `frontend/index.html`、`frontend/styles.css`、`frontend/app.js`、`frontend/mock-data.js` |
| 元数据目录 | `papers/catalog.json` |
| 测试 | `tests/test_*.py`、`docs/test-report.md` |
| 验收证据 | `docs/acceptance-evidence.md` |
| 说明文档 | `README.md` |

---

# 14. 本轮验收修复需求（Acceptance Fix）

> 本章汇总本轮针对真实 5 篇 PDF / 真实索引（83 页、243 chunks）的缺陷修复需求，作为第 5、7、9、12 章的补充；所有条目均需可验收，并与 A1–A11 对应。

## 14.1 速读卡质量修复 [A3]

1. **维度专属检索**：五个字段各自采用维度语义检索规则（研究问题 problem/question/challenge；方法 propose/model/encoder/retriever/训练方法；数据 dataset/training/dev/test/benchmark/corpus；主要结论 results/conclusion/improve/outperform/achieve；局限 limitation/future work/not/only），命中片段主题须与字段一致。
   - 验收条件：对 5 篇真实论文抽查速读卡，任一字段正文与 evidence 片段主题一致，不得出现跨维度片段。
2. **完整句与清洗**：摘句须为完整句，去除句首截断半句、合并多余空白、修复 ﬁ/ﬂ 连字。
   - 验收条件：抽查不得出现「ectors.」「been used as…」等截断且与字段无关的碎片。
3. **证据一致且不伪造**：每个有内容字段的 evidence 带一致 page 与 chunk_id 且可在索引回溯；找不到时标注「未在检索片段中找到可靠依据」。
   - 验收条件：evidence 的 chunk_id 存在于 index.json 且 page 匹配；占位字段明确说明。
4. **质量抽查通过**：修复后速读卡字段质量抽查通过。

## 14.2 对比表质量修复 [A4]

1. **复用维度检索与摘句**：对比单元格复用 14.1 的维度专属检索与完整句摘句逻辑。
2. **双重一致**：每格文本与 source 须同属该论文且符合该维度语义。
   - 验收条件：「方法/数据集/局限」等单元格抽查无错配句子。
3. **缺证据留空**：缺可靠证据时留空并说明，不跨字段、跨论文借用。

## 14.3 忽略规则修复 [A7 / A8]

1. **保留交付物**：`.gitignore` 不得忽略 `data/index/index.json`、`traces/*.json`、`traces/runs/*.json`；确保 traces 可提交并配合索引回溯。
2. **只忽略临时文件**：仅忽略 config.json、运行临时文件、__pycache__、.venv 等。
   - 验收条件：检查 `.gitignore`/`git status` 确认索引与 trace 未被忽略。

## 14.4 真实 MCP server [A5]

1. **stdio JSON-RPC server**：新增 `mcp_server.py`，支持 initialize/tools/list/tools/call，工具 `query_paper_metadata`（paper_id 可选），复用 `backend/tools/metadata_tool.py`。
2. **配置与自检**：新增 `mcp_settings.example.json`（不含密钥）与 `scripts/check_mcp.py`（或等价测试）。
3. **调用记录**：实际调用一次，脱敏记录写入 `evidence/mcp-call.json`。

## 14.5 交付文档与证据 [A8 / A9]

1. **prompts/**：新增目录，保存本轮实际使用的开发提示词摘要，至少含 spec/SDD、编码实现、验收修复三类。
2. **evidence/codearts-usage.md**：按时间顺序记录本次 CodeArts 会话实际动作（创建项目、生成 spec/tasks/design、实现代码、56 项测试、修复意图识别、构建 5 篇真实索引、生成三条 trace、修复验收问题）；不得编造模型或工具记录，不写任何密钥。
3. **docs/test-report.md 与 docs/acceptance-evidence.md**：删除「pypdf 未安装/无真实 PDF/部分满足」旧结论；写明 56/56 通过、5 篇 PDF、83 页、243 chunks、真实 trace 引用数量、API 冒烟结果；A1–A11 按实际产物给最终结论。
4. **README**：补充 MCP 真实启动/调用命令、evidence 目录、prompts 目录、真实索引与 trace 验收命令，确保新用户可运行。

## 14.6 交付红线与验收运行 [A1 / A10 / A11]

1. **不改动源数据**：不修改 `papers/pdf/` 中已下载的 5 篇 PDF；不执行外部网络请求；不提交任何 API Key。
2. **不覆盖真实索引**：不得用演示数据覆盖真实索引（真实索引为 83 页、243 chunks）。
3. **验收运行**：修复后须运行 `python -m unittest discover -s tests -v`、`python scripts/build_index.py`、`python scripts/generate_traces.py`、`python scripts/check_mcp.py`，并确认速读卡/对比字段质量抽查通过，如实汇报结果与遗留问题。
# 15. 第三轮 UI 迭代需求（证据优先的文献研究工作台）[A12]

将首页从"表单页"升级为证据优先的文献研究工作台，不改变技术架构（原生 HTML/CSS/JS、零构建、零第三方 UI 库、不新增网络请求）。

## 15.1 首屏项目仪表盘 [A12-1]

1. 在主内容区顶部、功能标签页之前增加**一条横向数据带**（非嵌套卡片堆叠），展示：论文数、总页数、chunks、真实 trace 数、运行模式、MCP 元数据工具状态。
2. 扩展 `GET /api/health` 增加字段：`page_count`（按索引中 `(paper_id, page)` 去重计数）、`trace_count`（`traces/*_trace.json` 数量，真实环境至少 3）、`skills_count=2`、`mcp_tool="query_paper_metadata"`；沿用 `paper_count`、`chunk_count`、`mode`、`index_loaded`。不伪造在线状态。
3. 前端从 health 响应填值：加载中显示占位（…），请求失败显示 `--`；不得写死 5/243。
4. 桌面为横向指标条；移动端改为 2 列网格。

## 15.2 可交互引用证据抽屉 [A12-2]

1. 问答每条 citation、速读卡每个字段 evidence、对比表每个 `cell.source` 均渲染为可点击**引用按钮**，按钮文本为「论文名 · 第N页 · chunk_id」。
2. 点击从右侧打开**证据抽屉**，显示：论文名/ID、页码、chunk_id、完整 snippet、相关检索分数（有则显示）。
3. 提供「复制引用」按钮，复制格式形如 `DPR, p.5, dpr:p5:c0`。
4. 抽屉支持：关闭按钮、点击遮罩关闭、Esc 关闭；打开时锁定 body 滚动；关闭后焦点回到触发按钮。桌面宽约 380–420px；移动端为底部抽屉/全宽面板且不遮满整屏。
5. 所有动态文本使用 `textContent`/`createElement`，禁止 `innerHTML`；`role="dialog"`、`aria-modal`、`aria-labelledby`；按钮有可识别名称。
6. 证据数据从**当前响应**的 `citations` / `retrieval_hits` / `evidence` / `cell.source` 建立本地索引，不新增网络请求。

## 15.3 视觉优化 [A12-3]

1. 保持原生 HTML/CSS/JS、零构建、零第三方 UI 库，不改技术架构。
2. 顶部栏、数据指标带、左侧论文库、主工作区层级明确；减少大面积空白与过多白卡片。
3. 配色：深蓝正文、蓝色主操作、青绿色表示"引用可用/索引正常"、琥珀色表示降级/提示。
4. 卡片圆角 ≤ 8px；统一 8px 间距；tab 改为 segmented 样式；按钮/输入框状态清晰。
5. 速读卡五字段便于快速扫描；对比表 sticky 表头、首列强调、行 hover；引用按钮下划线/浅青灰背景与清晰焦点环。
6. 移动端：仪表盘 2 列；证据抽屉从底部出现且不遮满整屏；表格横向滚动但不导致页面整体溢出；文本不重叠、触控尺寸合理。

## 15.4 验收项 [A12]

- A12-1：`/api/health` 含 `page_count`、`trace_count`(≥3)、`skills_count=2`、`mcp_tool`，前端不写死数值。
- A12-2：三类引用均可点击打开抽屉；抽屉信息完整；复制格式正确；关闭/遮罩/Esc/焦点回归/滚动锁定可用。
- A12-3：无 `innerHTML` 动态渲染；抽屉 ARIA 完整；视觉令牌与移动端适配达标。
- A12-4：`tests/test_api.py` 覆盖 health 新字段；新增 `tests/test_frontend_contract.py` 静态契约测试通过。
- 全程不覆盖真实索引与 trace、不改 `papers/pdf/`、不启动常驻服务。
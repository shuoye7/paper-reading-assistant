# Skill: paper-quick-read

单篇论文结构化速读卡（研究问题 / 方法 / 数据 / 主要结论 / 局限），与后端 `card` 能力一致。

## 1. 触发条件（When to use）

当用户希望对**单篇**论文生成速读卡 / 结构化摘要时触发，典型表达：

- “给我 DPR 的速读卡”“总结一下 REALM 这篇论文”
- 含关键词：速读、速读卡、总结、概括、摘要、card、summary、overview

> 若用户同时涉及多篇论文，应改用 `paper-compare` Skill（对比能力）。

## 2. 输入（Inputs）

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `paper_id` | string | 是 | 单篇论文标识，取值 `{dpr, fid, rag, realm, atlas}` |

对应接口：`POST /api/card`，请求体 `{ "paper_id": "dpr" }`。

## 3. 步骤（Steps）

1. 校验 `paper_id` 在白名单内，且该论文已在索引中（否则返回 `E_NOT_INDEXED`）。
2. 针对五个字段分别构造检索 query，并**强制按当前 `paper_id` 过滤**检索 Top-3 片段：
   - 研究问题：research question / problem / challenge
   - 方法：we propose / method / approach / architecture
   - 数据：dataset / benchmark / training data
   - 主要结论：results / outperform / findings
   - 局限：limitation / future work / drawback
3. offline 模式取各字段最高分证据句截断为字段正文；online 模式仅用该字段片段受约束生成。
4. 为每个有内容字段绑定至少一条引用（论文名、页码、chunk_id）。
5. 输出前统一做引用校验（存在性 / 论文一致 / 页码一致 / 片段一致）。
6. 组装并返回 `QuickReadCard`。

## 4. 输出模板（Output Template）

```json
{
  "paper_id": "dpr",
  "research_question": "……",
  "method": "……",
  "data": "……",
  "main_findings": "……",
  "limitations": "……",
  "evidence": {
    "research_question": [{"paper_id":"dpr","paper_name":"DPR","page":1,"chunk_id":"dpr:p1:c0","snippet":"……"}],
    "method": [{"paper_id":"dpr","paper_name":"DPR","page":3,"chunk_id":"dpr:p3:c0","snippet":"……"}],
    "data": [{"paper_id":"dpr","paper_name":"DPR","page":4,"chunk_id":"dpr:p4:c1","snippet":"……"}],
    "main_findings": [{"paper_id":"dpr","paper_name":"DPR","page":6,"chunk_id":"dpr:p6:c0","snippet":"……"}],
    "limitations": [{"paper_id":"dpr","paper_name":"DPR","page":9,"chunk_id":"dpr:p9:c0","snippet":"……"}]
  }
}
```

## 5. 引用要求（Citation Rules）

- 每个有内容的字段至少 1 条引用，必须含 **论文名、页码、chunk_id**。
- 引用必须真实存在于索引，且页码与 chunk 一致。
- 只摘录原文片段，禁止改写、续写或补全。

## 6. 失败兜底（Fallback）

| 情况 | 行为 |
| --- | --- |
| `paper_id` 非法 | 返回 `E_UNKNOWN_PAPER` |
| 论文未建索引 | 返回 `E_NOT_INDEXED`，提示先构建索引 |
| 某字段无检索依据 | 该字段写“原文未明确说明”，不放空、不编造 |
| 引用校验后全部非法 | 对应字段降级为占位说明 |

## 7. 最小验收案例（Minimal Acceptance Example）

**请求**

```http
POST /api/card
Content-Type: application/json

{ "paper_id": "dpr" }
```

**期望结构**（`data` 部分）

- 含全部五个字段且非空（无依据字段为“原文未明确说明”）；
- `evidence` 中每个有内容字段至少一条引用，`chunk_id` 形如 `dpr:p4:c1`；
- 所有 `chunk_id` 可在 `data/index/index.json` 反查到对应页码。
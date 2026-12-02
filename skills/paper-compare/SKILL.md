# Skill: paper-compare

2–5 篇论文横向对比表（方法 / 数据集 / 评价指标 / 主要结论 / 局限），与后端 `compare` 能力一致。

## 1. 触发条件（When to use）

当用户希望对**多篇（2–5）**论文做横向比较时触发，典型表达：

- “对比 DPR 和 FiD”“比较 RAG、REALM、Atlas 的方法和数据集”
- 含关键词：对比、比较、差异、区别、compare、comparison、versus、vs
- 或请求中显式选择了多篇论文

> 单篇总结请改用 `paper-quick-read` Skill。

## 2. 输入（Inputs）

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `paper_ids` | string[] | 是 | 2–5 篇论文标识，元素取自 `{dpr, fid, rag, realm, atlas}` |

对应接口：`POST /api/compare`，请求体 `{ "paper_ids": ["dpr", "fid", "rag"] }`。

## 3. 步骤（Steps）

1. 校验 `paper_ids` 去重后数量在 2–5 之间，且全部在白名单（否则 `E_COMPARE_RANGE` / `E_UNKNOWN_PAPER`）。
2. 固定五个维度：方法 / 数据集 / 评价指标 / 主要结论 / 局限。
3. 对每个 `(维度, 论文)` 单元格**独立检索**，检索时**强制 `paper_ids=[当前论文]`**（过滤发生在打分前）。
4. 有命中：取最高分证据生成 ≤200 字符单元格文本，绑定 `source` 引用；无命中：`text="未找到依据"`、`source=null`。
5. 组装 `维度 × 论文` 二维矩阵，统一做引用校验。
6. 返回 `ComparisonTable`，缺失单元格比例写入 `warning`。

## 4. 输出模板（Output Template）

```json
{
  "papers": ["dpr", "fid", "rag"],
  "dimensions": ["方法", "数据集", "评价指标", "主要结论", "局限"],
  "cells": [
    [
      {"dimension":"方法","paper_id":"dpr","text":"……","source":{"paper_id":"dpr","paper_name":"DPR","page":3,"chunk_id":"dpr:p3:c0","snippet":"……"}},
      {"dimension":"方法","paper_id":"fid","text":"……","source":{"paper_id":"fid","paper_name":"FiD","page":2,"chunk_id":"fid:p2:c0","snippet":"……"}}
    ]
  ]
}
```

`cells[dim][i]` 对应 `papers[i]`，每个单元格为 `{text, source}`。

## 5. 引用要求（Citation Rules）

- 每个有内容的单元格必须附 `source`，含论文名、页码、chunk_id。
- 单元格的 `source.paper_id` 必须等于该列论文，**禁止跨篇借用**。
- 只摘录原文片段，禁止改写或臆测。

## 6. 失败兜底（Fallback）

| 情况 | 行为 |
| --- | --- |
| 篇数 <2 或 >5 | 返回 `E_COMPARE_RANGE`，提示 2–5 篇 |
| 含未知 `paper_id` | 返回 `E_UNKNOWN_PAPER` |
| 某论文某维度无依据 | 该格写“未找到依据”，`source=null`，不得借用相邻论文内容 |

## 7. 最小验收案例（Minimal Acceptance Example）

**请求**

```http
POST /api/compare
Content-Type: application/json

{ "paper_ids": ["dpr", "fid", "rag"] }
```

**期望结构**（`data` 部分）

- `dimensions` 固定为五个维度；`cells` 为 5×3 二维矩阵；
- 每个有内容单元格含 `source` 且 `source.paper_id` 与列一致；
- 无依据单元格 `text="未找到依据"`、`source=null`；
- 所有 `source.chunk_id` 可在 `data/index/index.json` 反查。
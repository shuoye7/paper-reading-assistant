# 测试报告（test-report.md）

## 1. 测试范围与分层

| 层级 | 覆盖模块 | 测试文件 |
| --- | --- | --- |
| 单元测试 | 解析 / 切分 / 索引 / 检索 / 校验 / 元数据 | `test_pdf_parser.py` `test_chunker.py` `test_indexer.py` `test_retriever.py` `test_validation.py` `test_metadata.py` |
| 维度质量 | 维度检索/完整句摘句/连字/去截断/数字过滤 | `test_dimension.py` |
| 能力测试 | 问答 / 速读卡 / 对比 | `test_qa.py` `test_card.py` `test_compare.py` |
| LLM 降级 | online/offline/降级 | `test_llm.py` |
| MCP | stdio JSON-RPC 协议与工具调用 | `test_mcp.py` |
| 编排测试 | 意图路由 / 单 Agent / 兜底 / trace | `test_agent_flow.py` `test_trace.py` |
| 接口测试 | 7 个 REST 端点信封与状态码 | `test_api.py` |

## 2. 运行方式

```bash
python -m unittest discover -s tests -v
```

## 3. 环境

- Python 3.13.9（`.venv` 虚拟环境）。
- `pypdf`：**已安装**，真实 PDF 解析用例 `test_pdf_parser.test_real_pdf` 实际执行并通过（不再 skip）。

## 4. 结果摘要

| 项 | 数值 |
| --- | --- |
| 用例总数 | 78 |
| 通过 | 78 |
| 跳过 | 0 |
| 失败 | 0 |
| 通过率 | 100%（78/78） |

```
Ran 78 tests in 0.241s

OK
```

> 说明：首版 56 项；验收修复新增 14 项（维度 8 / MCP 5 / 速读卡质量 1）合计 70 项；第三轮 UI 迭代新增 `tests/test_frontend_contract.py`（7 项）与 `tests/test_api.py::test_health_fields`（1 项），现共 78 项，全部通过。

## 8. 第三轮 UI 迭代测试补充

- `test_api.py::test_health_fields`：校验 `/api/health` 新增 `page_count`（按论文+页码去重）、`trace_count`(≥3)、`skills_count=2`、`mcp_tool="query_paper_metadata"`、`chunk_count`。
- `test_frontend_contract.py`：静态校验 `#dashboard` 与 6 指标锚点、证据抽屉 `role="dialog"/aria-modal/aria-labelledby`、`drawer-close/drawer-copy/evidence-overlay`、`openEvidence/closeEvidence/buildEvidenceIndex/copyCurrentCitation`、`Escape`、`drawer-open`（body 锁滚动）、无 `.innerHTML`、复制格式 `, p.`；并回归校验 `#evidence-drawer.hidden`/`#evidence-overlay.hidden` 强制 `display: none !important`、抽屉与遮罩初始带 `hidden` 属性（该文件现共 7 项）。

## 5. 关键断言覆盖

- 解析：真实 PDF 页数>0、文本非空；缺失/损坏文件返回 `E_PARSE_FAILED`，不抛异常。
- 切分：`chunk_id` 正则与全库唯一、`page` 可回溯、单块 ≤2000。
- 索引：`catalog` 缺失抛 `CatalogError`；重复构建 `chunk_count` 不变（幂等）；chunk 五字段完整。
- 检索：命中含关键词且页码可回溯；`paper_ids` 过滤生效；无关 query 返回空；得分降序。
- 维度质量：连字 `ﬁ/ﬂ` 还原；`ectors.`/`been used as…` 等句首残句被丢弃；无维度关键词的句子不入选；`text ⊆ snippet`；`paper_id` 过滤。
- 校验：空/超长/非法 `paper_id`/页码越界返回对应错误码；注入样例被识别但不误拦。
- 元数据：全查/单查/未知/目录缺失四类。
- 问答：至少 1 条可回溯引用；无命中不伪造、返回 `E_NO_EVIDENCE`。
- 速读卡：五字段齐全、字段为完整句、无 `ectors` 类碎片、证据页码可回溯且 `text ⊆ snippet`、多篇被拒。
- 对比：5×N 矩阵、逐格来源属于该列论文且 `text ⊆ snippet`、范围越界拒绝、空单元不跨篇借用。
- LLM：无 Key 走 offline；网络异常/空输出降级。
- MCP：initialize 协议信息、tools/list 工具清单、tools/call 返回元数据；未知方法/工具错误码正确。
- 编排：四类意图路由、`unsupported` 附能力清单、能力异常转 `E_INTERNAL`、card/compare 写入 `skill`。
- 接口：状态码与统一信封、越界错误码。
- trace：12 字段完整、可序列化、密钥脱敏、runs/样例落盘。

## 6. 真实产物核对

| 产物 | 结果 |
| --- | --- |
| 真实索引 `data/index/index.json` | 5 篇 / 83 页 / 243 chunks |
| `traces/qa_trace.json` | 3 条可回溯引用 |
| `traces/card_trace.json` | 5 条可回溯引用 |
| `traces/compare_trace.json` | 15 条可回溯引用 |
| `evidence/mcp-call.json` | initialize/tools/list/tools/call 均 ok，redacted=true |
| API 冒烟（进程内 handlers） | `/api/health` paper_count=5、chunk_count=243；`/api/qa` 3 引用；`/api/metadata` dpr 正常 |

## 7. 未覆盖 / 待补充

- online 大模型真实调用（需在 `config.json` 配置有效 Key；offline 路径已完整覆盖）。
# evidence 材料索引（evidence/README.md）

本目录汇集本项目的验收证据与过程材料。以下路径均相对仓库根目录。

## 材料索引

| 材料 | 说明 | 位置（相对仓库根目录） |
| --- | --- | --- |
| CodeArts 使用记录 | 时间线：创建项目 → spec/tasks/design → 编码实现 → 测试 → 真实索引 → 三条 trace → 验收修复 → 第三轮 UI 迭代 | `evidence/codearts-usage.md` |
| UI 迭代提示词摘要 | 第三轮 UI 迭代提示词要义（仪表盘六指标 / 证据抽屉字段·交互·ARIA / 视觉与移动端） | `prompts/ui-iteration.md` |
| MCP 调用记录 | stdio JSON-RPC initialize / tools/list / tools/call 的脱敏调用记录（redacted） | `evidence/mcp-call.json` |
| API 冒烟 | 进程内 handlers 的 `/api/health`、`/api/qa`、`/api/metadata` 结果记录（未启动常驻服务） | `docs/acceptance-evidence.md`（附实测记录）、`evidence/codearts-usage.md`（第 7 节） |
| 真实索引 | 5 篇 / 83 页 / 243 chunks，可重建 | `data/index/index.json`（`python scripts/build_index.py`） |
| 三条真实 trace | qa / card / compare，引用均可回溯 | `traces/qa_trace.json`、`traces/card_trace.json`、`traces/compare_trace.json` |
| trace 逐次运行记录 | 每请求完整 trace | `traces/runs/*.json` |
| 桌面端首屏截图 | A9 前端可启动 / 布局 | `evidence/desktop-initial.png` |
| 概念问答截图 | A2 带引用问答 | `evidence/qa-desktop.png` |
| 速读卡截图 | A3 五字段 + 证据 | `evidence/card-desktop.png` |
| 横向对比截图 | A4 逐格来源 | `evidence/compare-desktop.png` |
| 元数据截图 | A5 本地元数据 | `evidence/metadata-desktop.png` |
| 引用证据抽屉截图 | A12-2 证据抽屉（论文名/页码/chunk_id/snippet/检索分数） | `evidence/evidence-drawer-desktop.png` |
| 移动端首屏截图 | A9 响应式布局 | `evidence/mobile-initial.png` |
| CodeArts 最终验收汇总截图 | A8 过程证据 | `evidence/screenshots/codearts-final-summary.png` |
| CodeArts 验收修复过程截图 | A8 过程证据 | `evidence/screenshots/codearts-fix-session.png` |
| CodeArts 第三轮 UI 迭代截图 | A8/A12 过程证据：码道对话、回归修补与文档收尾 | `evidence/screenshots/codearts-ui-iteration.png` |
| 结课项目演示视频 | 完整功能流程与最终界面演示 | `evidence/video/course-project-demo.mp4`；GitHub Release 附件 `v1.0-course-demo` |
| 运行日志（可选） | 历史服务运行输出 | `evidence/server.stdout.log`、`evidence/server.stderr.log` |

## 相关文档

- 测试报告：`docs/test-report.md`
- 验收证据清单：`docs/acceptance-evidence.md`
- 项目说明与启动：`README.md`

## 说明

- 所有路径均相对仓库根目录。
- 本目录不含任何 API Key；`config.json` 由 `.gitignore` 忽略。

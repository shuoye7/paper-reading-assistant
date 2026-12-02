# 提示词摘要：第三轮 UI 迭代

> 本文件沉淀第三轮 UI 迭代（两次 UI 迭代）的开发提示词要义（性质为摘要，不含任何密钥）。

## 背景

首轮实现与验收修复后，页面功能可用但界面偏基础：缺少首屏概览、引用不可交互回看证据、视觉与移动端适配不足。本轮在不改动真实数据的前提下聚焦前端体验。

## 三项目标

1. **首屏项目仪表盘**：主内容区顶部横向指标带，一览项目规模与运行状态。
2. **引用可点击并打开证据抽屉**：所有引用（问答 citation、速读卡 evidence、对比 `cell.source`）可点击回看原始证据。
3. **视觉优化与移动端适配**：统一配色与间距、分段标签页、对比表可读性，移动端不整体溢出。

## 仪表盘六指标

论文数 / 总页数 / Chunks / 真实 Trace / 运行模式 / MCP 元数据工具；数据来自 `GET /api/health`（`paper_count`、`page_count`、`chunk_count`、`trace_count`、`skills_count`、`mcp_tool`、`mode`）；加载中显示占位、失败显示 `--`，不写死数值；移动端 2 列。

## 证据抽屉：字段 / 交互 / ARIA

- **字段**：论文名/ID、页码、chunk_id、完整 snippet、检索分数。
- **交互**：点击引用从右侧打开（桌面约 400px、移动端为底部抽屉）；「复制引用」格式如 `DPR, p.5, dpr:p5:c0`；关闭按钮 / 点击遮罩 / Esc 关闭；打开时锁定 body 滚动；关闭后焦点回到触发按钮。
- **ARIA**：`role="dialog"`、`aria-modal="true"`、`aria-labelledby`；全部 `textContent`/`createElement` 渲染（无 `innerHTML`）。
- **回归**：初始隐藏须用 `#evidence-drawer.hidden`、`#evidence-overlay.hidden` 的 `display: none !important` 强制生效，避免被靠后的 `.drawer { display: flex }` 覆盖。

## 移动端与视觉要求

- **配色**：深蓝正文 + 蓝色主操作 + 青绿（引用可用）+ 琥珀（提示/降级）。
- **样式**：圆角 ≤ 8px、8px 间距；segmented 标签页；原生 CSS（不用 Tailwind/SCSS）。
- **对比表**：sticky 表头/首列、行 hover、横向滚动。
- **移动端**：仪表盘 2 列；证据抽屉底部弹出不遮满整屏；表格横向滚动。

## 约束（硬性）

禁止修改真实 PDF（`papers/pdf/`）、`data/index`、`traces`；不得改动 `config.json` 或任何密钥；前端保持原生零构建（原生 HTML/CSS/JS）。
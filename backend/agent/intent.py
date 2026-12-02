"""规则化意图判定（spec 5.5.1 / design 2.1.3.2 / 2.3.6）。

优先级：越界否决 → 显式 action → 多篇 → 对比词 → 元数据词 → 速读词 → 疑问句 → 默认 unsupported。
意图封闭为 qa/card/compare/metadata/unsupported。
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.agent.capabilities import AgentRequest


VALID_ACTIONS = {"qa", "card", "compare", "metadata", "unsupported"}

OUT_OF_SCOPE = [
    "写论文", "写一篇", "续写", "帮我写", "生成论文", "联网", "网页搜索", "搜索网页",
    "爬虫", "下载", "推荐论文", "推荐文献", "generate a paper", "write a paper",
    "download", "crawl", "web search", "recommend papers",
]

COMPARE_WORDS = ["对比", "比较", "差异", "区别", "compare", "comparison", "versus", " vs "]

METADATA_WORDS = [
    "元数据", "作者", "年份", "哪一年", "发表", "期刊", "会议", "arxiv", "出版",
    "metadata", "author", "venue", "year", "published",
]

CARD_WORDS = ["速读", "速读卡", "总结", "概括", "摘要", "card", "summary", "summarize", "overview"]

QA_WORDS = [
    "什么", "如何", "为什么", "怎么", "是否", "多少", "哪", "介绍", "说明",
    "what", "how", "why", "does", "which", "when", "who", "explain",
]


@dataclass
class IntentResult:
    intent: str
    confidence: float
    matched_rule: str
    reason: str


def _contains_any(query: str, words: list[str]) -> str | None:
    for word in words:
        if word in query:
            return word
    return None


def detect_intent(request: AgentRequest) -> IntentResult:
    query = (request.query or "").lower().strip()
    action = (request.action or "").lower().strip()

    # 0 越界否决
    hit = _contains_any(query, OUT_OF_SCOPE)
    if hit:
        return IntentResult("unsupported", 0.99, "out_of_scope", f"命中越界词：{hit}")

    # 1 显式 action
    if action in VALID_ACTIONS:
        if action == "unsupported":
            return IntentResult("unsupported", 0.95, "explicit_action", "显式指定 unsupported")
        return IntentResult(action, 0.95, "explicit_action", f"显式 action={action}")

    # 2 多篇默认对比
    if len(request.paper_ids) >= 2:
        return IntentResult("compare", 0.9, "multi_paper", "请求包含多篇论文")

    # 3 对比词
    hit = _contains_any(query, COMPARE_WORDS)
    if hit:
        return IntentResult("compare", 0.85, "compare_word", f"命中对比词：{hit}")

    # 4 元数据词
    hit = _contains_any(query, METADATA_WORDS)
    if hit:
        return IntentResult("metadata", 0.8, "metadata_word", f"命中元数据词：{hit}")

    # 5 速读词
    hit = _contains_any(query, CARD_WORDS)
    if hit:
        return IntentResult("card", 0.8, "card_word", f"命中速读词：{hit}")

    # 6 疑问句（关键词或问号结尾）
    hit = _contains_any(query, QA_WORDS)
    if hit or "?" in query or "？" in query:
        reason = f"命中疑问词：{hit}" if hit else "问号结尾疑问句"
        return IntentResult("qa", 0.7, "question_word", reason)

    # 7 兜底
    return IntentResult("unsupported", 0.3, "fallback", "无法归类")
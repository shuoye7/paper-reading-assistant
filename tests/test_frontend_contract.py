import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
INDEX_HTML = ROOT / "frontend" / "index.html"
APP_JS = ROOT / "frontend" / "app.js"
STYLES_CSS = ROOT / "frontend" / "styles.css"


class FrontendContractTest(unittest.TestCase):
    """静态契约测试：校验仪表盘、证据抽屉与安全渲染锚点（不启动服务）。"""

    @classmethod
    def setUpClass(cls):
        cls.html = INDEX_HTML.read_text(encoding="utf-8")
        cls.js = APP_JS.read_text(encoding="utf-8")
        cls.css = STYLES_CSS.read_text(encoding="utf-8")

    def test_dashboard_present(self):
        self.assertIn('id="dashboard"', self.html)
        for sid in (
            "stat-papers",
            "stat-pages",
            "stat-chunks",
            "stat-traces",
            "stat-mode",
            "stat-mcp",
        ):
            self.assertIn('id="%s"' % sid, self.html)

    def test_evidence_drawer_aria(self):
        self.assertIn('id="evidence-drawer"', self.html)
        self.assertIn('role="dialog"', self.html)
        self.assertIn('aria-modal="true"', self.html)
        self.assertIn('aria-labelledby="drawer-title"', self.html)
        self.assertIn('id="drawer-close"', self.html)
        self.assertIn('id="drawer-copy"', self.html)
        self.assertIn('id="evidence-overlay"', self.html)

    def test_drawer_behaviour_hooks(self):
        for fn in ("openEvidence", "closeEvidence", "buildEvidenceIndex", "copyCurrentCitation"):
            self.assertIn(fn, self.js)
        self.assertIn("Escape", self.js)
        self.assertIn("drawer-open", self.js)  # 打开时锁定 body 滚动

    def test_no_innerHTML_dynamic_rendering(self):
        self.assertNotIn(".innerHTML", self.js)
        self.assertIn("textContent", self.js)
        self.assertIn("createElement", self.js)

    def test_copy_format_and_citation_button(self):
        self.assertIn(", p.", self.js)  # 复制格式 name, p.page, chunk_id
        self.assertIn("cite-btn", self.js)
        self.assertIn("citeBtn", self.js)

    def test_hidden_drawer_rules_force_hide(self):
        # 回归：.drawer { display: flex } 会覆盖通用 .hidden，需用带 !important 的 ID 规则强制隐藏
        self.assertRegex(
            self.css, r"#evidence-drawer\.hidden\s*\{[^}]*display:\s*none\s*!important"
        )
        self.assertRegex(
            self.css, r"#evidence-overlay\.hidden\s*\{[^}]*display:\s*none\s*!important"
        )

    def test_drawer_and_overlay_initially_hidden(self):
        self.assertRegex(self.html, r'id="evidence-drawer"[^>]*\bhidden\b')
        self.assertRegex(self.html, r'id="evidence-overlay"[^>]*\bhidden\b')


if __name__ == "__main__":
    unittest.main()
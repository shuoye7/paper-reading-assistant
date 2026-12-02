"""REST 路由表（spec 7.4 / design 2.2.2.1）。"""

from __future__ import annotations


API_ROUTES = {
    ("GET", "/api/health"): "health",
    ("GET", "/api/papers"): "papers",
    ("GET", "/api/metadata"): "metadata",
    ("POST", "/api/agent"): "agent",
    ("POST", "/api/qa"): "qa",
    ("POST", "/api/card"): "card",
    ("POST", "/api/compare"): "compare",
}
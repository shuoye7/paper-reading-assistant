"""建索引 CLI：python scripts/build_index.py

打印构建报告（篇数/页数/chunk 数/失败项）。
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import ensure_runtime_dirs, load_config  # noqa: E402
from backend.ingest.indexer import build_index  # noqa: E402


def main() -> int:
    config = load_config()
    ensure_runtime_dirs(config)
    print(f"[build_index] catalog = {config.paths.catalog}")
    print(f"[build_index] pdf_dir = {config.paths.pdf_dir}")
    print(f"[build_index] out     = {config.paths.index}")

    report = build_index(config.paths.catalog, config.paths.pdf_dir, config.paths.index)

    print(f"[build_index] built_at = {report.built_at}")
    print(
        f"[build_index] papers={report.stats.get('paper_count', 0)} "
        f"pages={report.stats.get('page_count', 0)} "
        f"chunks={report.stats.get('chunk_count', 0)}"
    )
    if report.papers:
        print(f"[build_index] indexed papers: {', '.join(report.papers)}")
    for item in report.failed:
        print(f"[build_index][skip] {item.get('paper_id')}: {item.get('reason')}")
    if not report.ok:
        print("[build_index] 警告：未成功索引任何论文，请确认 papers/pdf/ 下已放置 PDF")
        return 1
    print("[build_index] done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
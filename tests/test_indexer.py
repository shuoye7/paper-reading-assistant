import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend.errors import CatalogError
from backend.ingest.indexer import build_index, load_index
from backend.ingest.pdf_parser import PageText, ParseResult


class IndexerTest(unittest.TestCase):
    def test_load_missing_returns_empty(self):
        idx = load_index("no-such-index.json")
        self.assertEqual(idx.chunks, [])

    def test_load_valid_fixture(self):
        fixture = Path(__file__).resolve().parent / "fixtures" / "sample_index.json"
        idx = load_index(fixture)
        self.assertEqual(len(idx.chunks), 2)
        self.assertIn("dpr", idx.papers)

    def test_load_wrong_schema_returns_empty(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"schema_version": 999, "chunks": [{"chunk_id": "x"}]}, fh)
            self.assertEqual(load_index(path).chunks, [])
        finally:
            os.remove(path)

    def test_catalog_missing_raises(self):
        with self.assertRaises(CatalogError):
            build_index("no-catalog.json", "pdfdir", "out.json")

    def test_build_idempotent_with_mock_parser(self):
        tmp = tempfile.mkdtemp()
        pdf_path = os.path.join(tmp, "fake.pdf")
        with open(pdf_path, "wb") as fh:
            fh.write(b"%PDF-1.4 fake")

        catalog = {
            "schema_version": 1,
            "papers": [
                {
                    "paper_id": "dpr",
                    "title": "DPR",
                    "authors": ["A"],
                    "year": 2020,
                    "venue": "EMNLP",
                    "arxiv_id": "2004.04906",
                    "pdf_path": pdf_path,
                }
            ],
        }
        catalog_path = os.path.join(tmp, "catalog.json")
        with open(catalog_path, "w", encoding="utf-8") as fh:
            json.dump(catalog, fh)
        out_path = os.path.join(tmp, "index.json")

        fake_parse = ParseResult(
            ok=True,
            pages=[
                PageText(1, "1 Introduction We propose a method about retrieval."),
                PageText(2, "3 Method The dataset is Natural Questions."),
            ],
            page_count=2,
        )
        with mock.patch("backend.ingest.indexer.parse_pdf", return_value=fake_parse):
            r1 = build_index(catalog_path, tmp, out_path)
            r2 = build_index(catalog_path, tmp, out_path)

        self.assertTrue(r1.ok)
        self.assertEqual(r1.stats["chunk_count"], r2.stats["chunk_count"], "重复构建应幂等")

        idx = load_index(out_path)
        self.assertEqual(idx.stats["paper_count"], 1)
        for chunk in idx.chunks:
            for field in ("chunk_id", "paper_id", "page", "section", "text"):
                self.assertIn(field, chunk)
            self.assertEqual(chunk["chunk_id"].split(":")[1], f"p{chunk['page']}")


if __name__ == "__main__":
    unittest.main()
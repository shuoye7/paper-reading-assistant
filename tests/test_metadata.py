import unittest

try:
    from tests.pa_fixtures import make_context, make_request
except ImportError:
    from pa_fixtures import make_context, make_request

from backend.capabilities.metadata import MetadataCapability
from backend.errors import E_CATALOG_ERROR, E_UNKNOWN_PAPER
from backend.tools.metadata_tool import query_paper_metadata


class MetadataTest(unittest.TestCase):
    def test_query_all(self):
        result = query_paper_metadata()
        self.assertTrue(result["ok"])
        self.assertGreaterEqual(len(result["data"]), 5)

    def test_query_single(self):
        result = query_paper_metadata("dpr")
        self.assertTrue(result["ok"])
        item = result["data"][0]
        self.assertEqual(item["paper_id"], "dpr")
        for field in ("title", "authors", "year", "venue", "arxiv_id", "pdf_path"):
            self.assertIn(field, item)

    def test_unknown_paper(self):
        result = query_paper_metadata("nope")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], E_UNKNOWN_PAPER)

    def test_catalog_missing(self):
        result = query_paper_metadata(catalog_path="no-such-catalog.json")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], E_CATALOG_ERROR)

    def test_capability(self):
        ctx = make_context()
        res = MetadataCapability().execute(make_request(action="metadata"), ctx)
        self.assertTrue(res.ok)
        self.assertGreaterEqual(len(res.output.get("items", [])), 5)


if __name__ == "__main__":
    unittest.main()
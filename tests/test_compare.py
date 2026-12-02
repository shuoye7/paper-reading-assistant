import unittest

try:
    from tests.pa_fixtures import make_context
except ImportError:
    from pa_fixtures import make_context

from backend.agent.capabilities import AgentRequest
from backend.capabilities.compare import DIMENSIONS, MISSING_TEXT, CompareCapability
from backend.errors import E_COMPARE_RANGE
from backend.ingest.indexer import IndexDocument


class CompareTest(unittest.TestCase):
    def test_matrix_structure_and_sources(self):
        ctx = make_context()
        res = CompareCapability().execute(AgentRequest(paper_ids=["dpr", "fid", "rag"]), ctx)
        self.assertTrue(res.ok)
        table = res.output
        self.assertEqual(table["papers"], ["dpr", "fid", "rag"])
        self.assertEqual(table["dimensions"], DIMENSIONS)
        self.assertEqual(len(table["cells"]), len(DIMENSIONS))
        chunk_map = {c["chunk_id"]: c for c in ctx.index.chunks}
        for di, row in enumerate(table["cells"]):
            self.assertEqual(len(row), 3)
            for pi, cell in enumerate(row):
                self.assertEqual(cell["paper_id"], table["papers"][pi])
                if cell["source"] is not None:
                    self.assertEqual(cell["source"]["paper_id"], table["papers"][pi])
                    self.assertIn(cell["source"]["chunk_id"], chunk_map)
                    self.assertIn(cell["text"], cell["source"]["snippet"])

    def test_range_rejected(self):
        ctx = make_context()
        res = CompareCapability().execute(AgentRequest(paper_ids=["dpr"]), ctx)
        self.assertFalse(res.ok)
        self.assertEqual(res.error["code"], E_COMPARE_RANGE)

    def test_missing_cell_not_borrowed(self):
        chunks = [
            {
                "chunk_id": "dpr:p1:c0",
                "paper_id": "dpr",
                "page": 1,
                "section": "3 Method",
                "text": "We propose a dual encoder method and model architecture.",
            },
            {
                "chunk_id": "fid:p1:c0",
                "paper_id": "fid",
                "page": 1,
                "section": "1 Introduction",
                "text": "We propose a fusion in decoder method. The dataset is Natural Questions. "
                "Evaluation metrics include exact match. Results improve. However a limitation is cost.",
            },
        ]
        idx = IndexDocument(
            schema_version=1,
            built_at="x",
            papers=["dpr", "fid"],
            stats={"paper_count": 2, "page_count": 2, "chunk_count": 2},
            chunks=chunks,
            titles={"dpr": "DPR", "fid": "FiD"},
        )
        ctx = make_context(index=idx)
        res = CompareCapability().execute(AgentRequest(paper_ids=["dpr", "fid"]), ctx)
        self.assertTrue(res.ok)
        di = DIMENSIONS.index("数据集")
        dpr_cell = res.output["cells"][di][0]
        fid_cell = res.output["cells"][di][1]
        self.assertEqual(dpr_cell["text"], MISSING_TEXT)
        self.assertIsNone(dpr_cell["source"])
        self.assertIsNotNone(fid_cell["source"])
        self.assertEqual(fid_cell["source"]["paper_id"], "fid")


if __name__ == "__main__":
    unittest.main()
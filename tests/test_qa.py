import unittest

try:
    from tests.pa_fixtures import make_context
except ImportError:
    from pa_fixtures import make_context

from backend.agent.capabilities import AgentRequest
from backend.capabilities.qa import QACapability
from backend.errors import E_NO_EVIDENCE


class QATest(unittest.TestCase):
    def test_answer_has_traceable_citation(self):
        ctx = make_context()
        res = QACapability().execute(
            AgentRequest(query="What dataset does DPR use?", paper_ids=["dpr"]), ctx
        )
        self.assertTrue(res.ok)
        self.assertGreaterEqual(len(res.citations), 1)
        chunk_map = {c["chunk_id"]: c for c in ctx.index.chunks}
        for cit in res.citations:
            self.assertIn(cit["chunk_id"], chunk_map)
            self.assertEqual(chunk_map[cit["chunk_id"]]["page"], cit["page"])
            self.assertEqual(chunk_map[cit["chunk_id"]]["paper_id"], cit["paper_id"])
        self.assertIn("answer", res.output)

    def test_no_evidence_does_not_fabricate(self):
        ctx = make_context()
        res = QACapability().execute(
            AgentRequest(query="zzzz qqqq wwww", paper_ids=["dpr"]), ctx
        )
        self.assertFalse(res.ok)
        self.assertEqual(res.citations, [])
        self.assertEqual(res.termination_reason, "no_evidence")
        self.assertEqual(res.error["code"], E_NO_EVIDENCE)


if __name__ == "__main__":
    unittest.main()
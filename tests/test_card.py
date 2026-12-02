import unittest

try:
    from tests.pa_fixtures import make_context
except ImportError:
    from pa_fixtures import make_context

from backend.agent.capabilities import AgentRequest
from backend.capabilities.card import CardCapability
from backend.errors import E_INPUT_INVALID
from backend.retrieval.dimension import FIELD_TO_DIMENSION, PLACEHOLDER


class CardTest(unittest.TestCase):
    def test_five_fields_and_evidence(self):
        ctx = make_context()
        res = CardCapability().execute(AgentRequest(paper_ids=["dpr"]), ctx)
        self.assertTrue(res.ok)
        card = res.output
        self.assertEqual(card["paper_id"], "dpr")
        for field in FIELD_TO_DIMENSION:
            self.assertIn(field, card)
            self.assertTrue(str(card[field]).strip())
        self.assertIn("evidence", card)
        for field in FIELD_TO_DIMENSION:
            self.assertIn(field, card["evidence"])
            if card[field] != PLACEHOLDER:
                self.assertGreaterEqual(len(card["evidence"][field]), 1)

    def test_evidence_pages_traceable_and_text_subset(self):
        ctx = make_context()
        res = CardCapability().execute(AgentRequest(paper_ids=["dpr"]), ctx)
        chunk_map = {c["chunk_id"]: c for c in ctx.index.chunks}
        for field, cites in res.output["evidence"].items():
            for cit in cites:
                self.assertIn(cit["chunk_id"], chunk_map)
                self.assertEqual(chunk_map[cit["chunk_id"]]["page"], cit["page"])
                self.assertIn(res.output[field], cit["snippet"])

    def test_no_fragment_in_fields(self):
        ctx = make_context()
        res = CardCapability().execute(AgentRequest(paper_ids=["dpr"]), ctx)
        for field in FIELD_TO_DIMENSION:
            value = str(res.output[field])
            self.assertFalse(value.startswith("ectors"), field)
            self.assertTrue(value == PLACEHOLDER or value[:1].isupper(), field)

    def test_multi_paper_rejected(self):
        ctx = make_context()
        res = CardCapability().execute(AgentRequest(paper_ids=["dpr", "fid"]), ctx)
        self.assertFalse(res.ok)
        self.assertEqual(res.error["code"], E_INPUT_INVALID)


if __name__ == "__main__":
    unittest.main()
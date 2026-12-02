import unittest

try:
    from tests.pa_fixtures import make_context
except ImportError:
    from pa_fixtures import make_context

from backend.retrieval.dimension import (
    COMPARE_DIMENSION_TO_KEY,
    DIMENSION_TERMS,
    FIELD_TO_DIMENSION,
    extract_complete_sentence,
    is_truncated_head,
    normalize_text,
    pick_dimension_evidence,
    search_dimension,
    split_sentences,
)


class DimensionTest(unittest.TestCase):
    def test_normalize_ligatures(self):
        self.assertEqual(normalize_text("ef\ufb01ciency \ufb02ow"), "efficiency flow")
        self.assertEqual(normalize_text("a   b\n\tc"), "a b c")

    def test_split_sentences(self):
        sents = split_sentences("We propose a model. The dataset is NQ! Results improve.")
        self.assertEqual(len(sents), 3)

    def test_truncated_head(self):
        self.assertTrue(is_truncated_head("ectors."))
        self.assertTrue(is_truncated_head("been used as input"))
        self.assertFalse(is_truncated_head("We propose a dual encoder."))

    def test_extract_complete_sentence_drops_fragment(self):
        text = "ectors. This dataset is used for training. Another unrelated sentence."
        out = extract_complete_sentence(text, "data", max_len=100)
        self.assertEqual(out, "This dataset is used for training.")
        self.assertNotIn("ectors", out)

    def test_extract_none_when_no_term(self):
        out = extract_complete_sentence("The weather is nice today.", "limitations")
        self.assertEqual(out, "")

    def test_dimension_maps(self):
        self.assertEqual(set(FIELD_TO_DIMENSION.values()), {
            "research_question", "method", "data", "main_findings", "limitations"
        })
        self.assertEqual(COMPARE_DIMENSION_TO_KEY["评价指标"], "metric")
        self.assertIn("metric", DIMENSION_TERMS)

    def test_pick_evidence_text_subset_snippet(self):
        ctx = make_context()
        ev = pick_dimension_evidence(ctx.retriever, "dpr", "data", max_len=200)
        self.assertIsNotNone(ev)
        self.assertTrue(ev.chunk_id.startswith("dpr:"))
        self.assertEqual(ev.paper_id, "dpr")
        self.assertIn(ev.text, ev.snippet)
        self.assertTrue(ev.consistent)

    def test_search_dimension_filters_paper(self):
        ctx = make_context()
        hits = search_dimension(ctx.retriever, "dpr", "method", top_k=6)
        self.assertTrue(all(h.paper_id == "dpr" for h in hits))


if __name__ == "__main__":
    unittest.main()
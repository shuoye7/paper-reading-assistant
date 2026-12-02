import unittest

try:
    from tests.pa_fixtures import make_index
except ImportError:  # 兼容从 tests 目录直接运行
    from pa_fixtures import make_index

from backend.retrieval.retriever import Retriever


class RetrieverTest(unittest.TestCase):
    def setUp(self):
        self.index = make_index()
        self.retriever = Retriever(self.index)

    def test_hit_contains_keyword_and_page(self):
        hits = self.retriever.search("dataset Natural Questions", paper_ids=["dpr"])
        self.assertGreaterEqual(len(hits), 1)
        top = hits[0]
        self.assertEqual(top.paper_id, "dpr")
        self.assertIn(top.page, (1, 2))
        self.assertRegex(top.chunk_id, r"^dpr:p\d+:c\d+$")
        self.assertLessEqual(len(top.snippet), 320)

    def test_paper_filter(self):
        hits = self.retriever.search("dataset", paper_ids=["dpr"])
        self.assertTrue(all(h.paper_id == "dpr" for h in hits))

    def test_unrelated_query_empty(self):
        hits = self.retriever.search("zzzz qqqq wwww")
        self.assertEqual(hits, [])

    def test_scores_descending(self):
        hits = self.retriever.search("retrieval method dataset results", top_k=8)
        scores = [h.score for h in hits]
        self.assertEqual(scores, sorted(scores, reverse=True))


if __name__ == "__main__":
    unittest.main()
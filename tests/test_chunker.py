import re
import unittest

from backend.ingest.chunker import chunk_pages
from backend.ingest.pdf_parser import PageText


CHUNK_ID_RE = re.compile(r"^[a-zA-Z0-9_]+:p\d+:c\d+$")


class ChunkerTest(unittest.TestCase):
    def _pages(self):
        long_body = " ".join(["This is a sentence about retrieval augmented generation."] * 60)
        return [
            PageText(page=1, text="1 Introduction\n" + long_body + "\n\nMETHOD OVERVIEW\nWe propose a method."),
            PageText(page=2, text="3 Method\nWe propose a dual encoder. Experiments show good results."),
        ]

    def test_chunk_ids_and_fields(self):
        chunks = chunk_pages("dpr", self._pages())
        self.assertGreater(len(chunks), 0)
        ids = [c.chunk_id for c in chunks]
        self.assertEqual(len(ids), len(set(ids)), "chunk_id 必须全库唯一")
        for c in chunks:
            self.assertRegex(c.chunk_id, CHUNK_ID_RE)
            self.assertIn(c.page, (1, 2))
            self.assertLessEqual(len(c.text), 2000)
            self.assertIsInstance(c.section, str)

    def test_page_backtrack(self):
        chunks = chunk_pages("dpr", self._pages())
        for c in chunks:
            prefix = c.chunk_id.split(":")[1]
            self.assertEqual(prefix, f"p{c.page}")

    def test_chunk_id_page_index_contiguous(self):
        chunks = chunk_pages("dpr", self._pages())
        page1 = [c for c in chunks if c.page == 1]
        indices = [int(c.chunk_id.split(":c")[1]) for c in page1]
        self.assertEqual(indices, list(range(len(page1))))


if __name__ == "__main__":
    unittest.main()
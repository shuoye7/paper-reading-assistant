import tempfile
import unittest
from types import SimpleNamespace

try:
    from tests.pa_fixtures import FakeLLM, make_config, make_index
except ImportError:
    from pa_fixtures import FakeLLM, make_config, make_index

from backend.agent.orchestrator import Orchestrator
from backend.api import handlers
from backend.retrieval.retriever import Retriever
from backend.trace.tracer import Tracer


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.config = make_config(self.tmp)
        self.index = make_index()
        self.retriever = Retriever(self.index)
        self.llm = FakeLLM()
        self.tracer = Tracer(self.config)
        self.orch = Orchestrator(
            self.config, self.index, self.retriever, self.llm, self.tracer
        )
        self.state = SimpleNamespace(
            config=self.config,
            index=self.index,
            retriever=self.retriever,
            llm=self.llm,
            tracer=self.tracer,
            orchestrator=self.orch,
        )

    def test_health(self):
        status, env = handlers.handle_health(self.state)
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertEqual(env["data"]["paper_count"], 5)

    def test_papers(self):
        status, env = handlers.handle_papers(self.state)
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertGreaterEqual(len(env["data"]), 5)
        self.assertIn("indexed", env["data"][0])

    def test_qa(self):
        status, env = handlers.handle_qa(self.state, {"query": "What dataset does DPR use?", "paper_ids": ["dpr"]})
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertIn("citations", env["data"])

    def test_card(self):
        status, env = handlers.handle_card(self.state, {"paper_id": "dpr"})
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertIn("research_question", env["data"])

    def test_compare(self):
        status, env = handlers.handle_compare(self.state, {"paper_ids": ["dpr", "fid", "rag"]})
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertEqual(len(env["data"]["cells"]), 5)

    def test_compare_range_bad_request(self):
        status, env = handlers.handle_compare(self.state, {"paper_ids": ["dpr"]})
        self.assertEqual(status, 400)
        self.assertFalse(env["ok"])
        self.assertEqual(env["error"]["code"], "E_COMPARE_RANGE")

    def test_metadata(self):
        status, env = handlers.handle_metadata(self.state, {"paper_id": ["dpr"]})
        self.assertEqual(status, 200)
        self.assertTrue(env["ok"])
        self.assertEqual(len(env["data"]["items"]), 1)

    def test_agent_unsupported_status(self):
        status, env = handlers.handle_agent(self.state, {"query": "随便写一段论文正文"})
        self.assertEqual(status, 200)
        self.assertFalse(env["ok"])
        self.assertEqual(env["error"]["code"], "E_UNSUPPORTED")


if __name__ == "__main__":
    unittest.main()
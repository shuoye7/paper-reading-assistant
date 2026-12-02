import json
import tempfile
import unittest
from pathlib import Path

try:
    from tests.pa_fixtures import FakeLLM, make_config, make_index
except ImportError:
    from pa_fixtures import FakeLLM, make_config, make_index

from backend.agent.capabilities import AgentRequest
from backend.agent.intent import detect_intent
from backend.agent.orchestrator import Orchestrator
from backend.errors import E_INTERNAL, E_UNSUPPORTED
from backend.retrieval.retriever import Retriever
from backend.trace.tracer import Tracer


class _BrokenCapability:
    name = "qa"

    def execute(self, request, context):
        raise RuntimeError("boom")


class AgentFlowTest(unittest.TestCase):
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

    def test_intent_detection(self):
        self.assertEqual(detect_intent(AgentRequest(query="DPR 用了什么数据集？")).intent, "qa")
        self.assertEqual(detect_intent(AgentRequest(paper_ids=["dpr"], action="card")).intent, "card")
        self.assertEqual(detect_intent(AgentRequest(paper_ids=["dpr", "fid"])).intent, "compare")
        self.assertEqual(detect_intent(AgentRequest(query="DPR 的作者是谁")).intent, "metadata")
        self.assertEqual(detect_intent(AgentRequest(query="帮我写一篇论文")).intent, "unsupported")

    def test_qa_route(self):
        env = self.orch.handle(AgentRequest(query="What dataset does DPR use?", paper_ids=["dpr"]))
        self.assertTrue(env["ok"])
        self.assertTrue(env["trace_id"])

    def test_card_route_writes_skill(self):
        env = self.orch.handle(AgentRequest(paper_ids=["dpr"], action="card"))
        self.assertTrue(env["ok"])
        trace_path = Path(self.config.paths.traces_dir) / "card_trace.json"
        self.assertTrue(trace_path.exists())
        record = json.loads(trace_path.read_text(encoding="utf-8"))
        self.assertEqual(record["skill"], "paper-quick-read")
        self.assertEqual(record["intent"], "card")

    def test_compare_route_writes_skill(self):
        env = self.orch.handle(AgentRequest(paper_ids=["dpr", "fid"], action="compare"))
        self.assertTrue(env["ok"])
        record = json.loads((Path(self.config.paths.traces_dir) / "compare_trace.json").read_text(encoding="utf-8"))
        self.assertEqual(record["skill"], "paper-compare")

    def test_metadata_route(self):
        env = self.orch.handle(AgentRequest(query="DPR 的作者", action="metadata"))
        self.assertTrue(env["ok"])
        self.assertGreaterEqual(len(env["data"].get("items", [])), 5)

    def test_unsupported_fallback(self):
        env = self.orch.handle(AgentRequest(query="帮我写一篇论文并联网搜索"))
        self.assertFalse(env["ok"])
        self.assertEqual(env["error"]["code"], E_UNSUPPORTED)
        self.assertIn("supported_capabilities", env["error"])

    def test_exception_becomes_internal(self):
        self.orch.registry["qa"] = _BrokenCapability()
        env = self.orch.handle(AgentRequest(query="DPR 数据集？", paper_ids=["dpr"]))
        self.assertFalse(env["ok"])
        self.assertEqual(env["error"]["code"], E_INTERNAL)


if __name__ == "__main__":
    unittest.main()
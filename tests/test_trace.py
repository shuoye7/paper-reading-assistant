import json
import tempfile
import unittest
from pathlib import Path

try:
    from tests.pa_fixtures import make_config
except ImportError:
    from pa_fixtures import make_config

from backend.agent.capabilities import AgentRequest, CapabilityResult
from backend.trace.tracer import TraceContext, Tracer


EXPECTED_FIELDS = {
    "trace_id",
    "timestamp",
    "input",
    "intent",
    "capability",
    "skill",
    "retrieval_hits",
    "citations",
    "output",
    "termination_reason",
    "duration_ms",
    "error",
}


class TraceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.config = make_config(self.tmp)
        self.tracer = Tracer(self.config)

    def test_record_complete_and_persisted(self):
        ctx = self.tracer.begin(AgentRequest(query="q", paper_ids=["dpr"], mode="offline", action="qa"))
        ctx.intent = "qa"
        ctx.capability = "qa"
        ctx.skill = None
        result = CapabilityResult(
            ok=True,
            output={"answer": "a"},
            retrieval_hits=[{"chunk_id": "dpr:p1:c0", "paper_id": "dpr", "page": 1, "score": 1.0, "snippet": "s"}],
            citations=[{"paper_id": "dpr", "paper_name": "DPR", "page": 1, "chunk_id": "dpr:p1:c0", "snippet": "s"}],
            termination_reason="success",
        )
        record = self.tracer.finish(ctx, result, "success")
        data = record.to_dict()
        self.assertEqual(set(data.keys()), EXPECTED_FIELDS)
        json.loads(json.dumps(data))  # 可序列化
        self.assertEqual(data["intent"], "qa")

        run_file = Path(self.config.paths.traces_runs) / f"{record.trace_id}.json"
        self.assertTrue(run_file.exists())
        qa_file = Path(self.config.paths.traces_dir) / "qa_trace.json"
        self.assertTrue(qa_file.exists())

    def test_sanitize_sensitive(self):
        ctx = self.tracer.begin(AgentRequest(query="q"))
        ctx.intent = "metadata"
        ctx.capability = "metadata"
        ctx.input = {"query": "q", "api_key": "secret-key", "nested": {"token": "abc"}}
        record = self.tracer.finish(ctx, CapabilityResult(ok=True), "success")
        data = record.to_dict()
        self.assertEqual(data["input"]["api_key"], "***")
        self.assertEqual(data["input"]["nested"]["token"], "***")


if __name__ == "__main__":
    unittest.main()
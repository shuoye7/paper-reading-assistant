import unittest

from backend.config import AppConfig, LlmConfig, PathConfig, TimeoutConfig
from backend.llm.client import LLMClient


def make_cfg(online: bool) -> AppConfig:
    llm = LlmConfig(
        provider="openai",
        api_key="test-key" if online else "",
        base_url="https://example.invalid/v1",
        model="test-model",
        mode="online" if online else "offline",
    )
    return AppConfig(
        mode="online" if online else "offline",
        llm=llm,
        paths=PathConfig(),
        timeouts=TimeoutConfig(llm_timeout=0.1, llm_max_retries=0),
    )


class LLMTest(unittest.TestCase):
    def test_offline_is_online_false(self):
        client = LLMClient(make_cfg(False))
        self.assertFalse(client.is_online())
        result = client.generate("qa", "question", [])
        self.assertFalse(result.ok)
        self.assertIn(result.mode, ("offline",))
        self.assertEqual(result.warning, "offline_mode")

    def test_online_success(self):
        client = LLMClient(make_cfg(True))
        self.assertTrue(client.is_online())
        client._call_online = lambda prompt: "online answer"  # type: ignore
        result = client.generate("qa", "question", [])
        self.assertTrue(result.ok)
        self.assertEqual(result.mode, "online")
        self.assertEqual(result.text, "online answer")

    def test_degraded_on_network_error(self):
        client = LLMClient(make_cfg(True))

        def boom(prompt):
            raise TimeoutError("timeout")

        client._call_online = boom  # type: ignore
        result = client.generate("qa", "question", [])
        self.assertFalse(result.ok)
        self.assertEqual(result.mode, "degraded")
        self.assertEqual(result.warning, "degraded_to_offline")

    def test_degraded_on_invalid_output(self):
        client = LLMClient(make_cfg(True))
        client._call_online = lambda prompt: ""  # type: ignore
        result = client.generate("qa", "question", [])
        self.assertFalse(result.ok)
        self.assertEqual(result.mode, "degraded")


if __name__ == "__main__":
    unittest.main()
import json
import unittest

import mcp_server


class McpServerTest(unittest.TestCase):
    def test_initialize(self):
        result = mcp_server.handle({"method": "initialize", "params": {}})
        self.assertIn("protocolVersion", result)
        self.assertEqual(result["serverInfo"]["name"], "paper-reading-assistant")
        self.assertIn("tools", result["capabilities"])

    def test_tools_list(self):
        result = mcp_server.handle({"method": "tools/list", "params": {}})
        names = [t["name"] for t in result["tools"]]
        self.assertIn("query_paper_metadata", names)

    def test_tools_call(self):
        result = mcp_server.handle(
            {
                "method": "tools/call",
                "params": {"name": "query_paper_metadata", "arguments": {"paper_id": "dpr"}},
            }
        )
        self.assertFalse(result["isError"])
        payload = json.loads(result["content"][0]["text"])
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"][0]["paper_id"], "dpr")

    def test_unknown_method(self):
        with self.assertRaises(mcp_server.RpcError) as ctx:
            mcp_server.handle({"method": "no/such", "params": {}})
        self.assertEqual(ctx.exception.code, -32601)

    def test_unknown_tool(self):
        with self.assertRaises(mcp_server.RpcError) as ctx:
            mcp_server.handle(
                {"method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}}
            )
        self.assertEqual(ctx.exception.code, -32602)


if __name__ == "__main__":
    unittest.main()
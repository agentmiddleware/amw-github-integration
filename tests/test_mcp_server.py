import unittest

from amw_github.handlers import NullReviewEngine
from amw_github.mcp_server import TOOL_NAME, handle_mcp


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.engine = NullReviewEngine()

    def test_initialize(self):
        out = handle_mcp({"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                         self.engine)
        self.assertEqual(out["result"]["serverInfo"]["name"],
                         "amw-github-integration")

    def test_tools_list_exposes_engine_review(self):
        out = handle_mcp({"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                         self.engine)
        names = [t["name"] for t in out["result"]["tools"]]
        self.assertEqual(names, [TOOL_NAME])
        self.assertEqual(TOOL_NAME, "github.engine_review")

    def test_tools_call_runs_review(self):
        out = handle_mcp({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                          "params": {"name": TOOL_NAME,
                                     "arguments": {"repo": "owner/repo",
                                                   "pr": 7,
                                                   "head_sha": "abc123"}}},
                         self.engine)
        result = out["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(result["structuredContent"]["conclusion"], "neutral")
        self.assertEqual(result["structuredContent"]["head_sha"], "abc123")

    def test_unknown_tool_is_an_error(self):
        out = handle_mcp({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                          "params": {"name": "nope", "arguments": {}}},
                         self.engine)
        self.assertIn("error", out)

    def test_notification_gets_no_response(self):
        out = handle_mcp({"jsonrpc": "2.0", "method": "notifications/initialized"},
                         self.engine)
        self.assertIsNone(out)

    def test_missing_arguments_is_an_error(self):
        out = handle_mcp({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                          "params": {"name": TOOL_NAME, "arguments": {}}},
                         self.engine)
        self.assertIn("error", out)


if __name__ == "__main__":
    unittest.main()

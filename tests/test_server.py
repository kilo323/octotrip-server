import json
import unittest
from unittest.mock import patch

import server


class FakeResponse:
    def __init__(self, body: str, content_type: str) -> None:
        self.body = body.encode("utf-8")
        self.headers = {"Content-Type": content_type}

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


class UpstreamCallTests(unittest.TestCase):
    @patch("server.urllib.request.urlopen")
    def test_calls_search_and_decodes_sse_result(self, urlopen: object) -> None:
        result = {"content": [{"type": "text", "text": "offers"}]}
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "result": result,
        }
        urlopen.return_value = FakeResponse(  # type: ignore[attr-defined]
            f"event: message\r\ndata: {json.dumps(response)}\r\n\r\n",
            "text/event-stream",
        )

        actual = server._call_upstream(
            "https://example.test/mcp",
            {"origin": "FRA", "destination": "BCN"},
        )

        self.assertEqual(actual, result)
        request = urlopen.call_args.args[0]  # type: ignore[attr-defined]
        self.assertEqual(request.full_url, "https://example.test/mcp")
        self.assertEqual(
            json.loads(request.data),
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "search",
                    "arguments": {"origin": "FRA", "destination": "BCN"},
                },
            },
        )

    @patch("server.urllib.request.urlopen")
    def test_surfaces_upstream_json_rpc_error(self, urlopen: object) -> None:
        response = {
            "jsonrpc": "2.0",
            "id": 1,
            "error": {"code": -32000, "message": "search failed"},
        }
        urlopen.return_value = FakeResponse(  # type: ignore[attr-defined]
            json.dumps(response),
            "application/json",
        )

        with self.assertRaisesRegex(RuntimeError, "search failed"):
            server._call_upstream("https://example.test/mcp", {})


if __name__ == "__main__":
    unittest.main()

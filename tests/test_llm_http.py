"""Exercise the real HTTP transport against a throwaway local server (no network, no model needed)."""

import pathlib
import sys
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

# Self-contained on purpose: this test must run as soon as its own module is committed, without tests/helpers.py
# (which imports the whole stack).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant.config import Settings  # noqa: E402
from custody_assistant.llm_fallback import LLMFallback  # noqa: E402

INTENTS = ("get_status", "help")


class _Handler(BaseHTTPRequestHandler):
    seen: list = []

    def do_POST(self):  # noqa: N802 (http.server naming)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if self.path.startswith("/redirect"):
            self.send_response(307)
            self.send_header("Location", "http://127.0.0.1:1/elsewhere")
            self.end_headers()
            return
        reply = json.dumps({"choices": [{"message": {"content": "get_status"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    def log_message(self, *args):  # keep test output quiet
        pass


class RealTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.server = HTTPServer(("127.0.0.1", 0), _Handler)
        except OSError as exc:  # restricted environments may forbid sockets
            raise unittest.SkipTest(f"cannot bind a local test server: {exc}")
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def make(self, path="/v1", key="k-123"):
        settings = Settings(db_path=":memory:", log_path="x.log", llm_base_url=f"http://127.0.0.1:{self.port}{path}",
                            llm_model="test-model", llm_allowed_hosts=("127.0.0.1",), llm_api_key=key,
                            llm_timeout_seconds=5.0)
        return LLMFallback(settings)

    def test_round_trip_sends_masked_text_model_and_bearer_key(self):
        _Handler.seen.clear()
        self.assertEqual("get_status", self.make().classify("PERSON has SAMPLEID", INTENTS))
        sent = _Handler.seen[-1]
        self.assertEqual("/v1/chat/completions", sent["path"])
        self.assertEqual("Bearer k-123", sent["auth"])
        self.assertEqual("test-model", sent["body"]["model"])
        self.assertEqual("PERSON has SAMPLEID", sent["body"]["messages"][-1]["content"])

    def test_no_key_means_no_authorization_header(self):
        _Handler.seen.clear()
        self.make(key="").classify("x", INTENTS)
        self.assertIsNone(_Handler.seen[-1]["auth"])

    def test_redirects_are_not_followed(self):
        _Handler.seen.clear()
        self.assertIsNone(self.make(path="/redirect").classify("x", INTENTS))
        self.assertEqual(1, len(_Handler.seen))  # only the original request reached the server


if __name__ == "__main__":
    unittest.main()

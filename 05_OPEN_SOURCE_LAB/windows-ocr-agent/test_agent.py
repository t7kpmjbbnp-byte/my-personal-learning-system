import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("windows-ocr-agent.py")
spec = importlib.util.spec_from_file_location("sach_troi_ocr_agent", SCRIPT)
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)

class FakeResponse:
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit=-1): return b'{"job":null}'

class AgentTests(unittest.TestCase):
    def test_script_compiles_and_has_expected_entrypoints(self):
        source = SCRIPT.read_text(encoding="utf-8")
        compile(source, str(SCRIPT), "exec")
        for name in ("config", "heartbeat", "render", "process", "main"):
            self.assertTrue(callable(getattr(agent, name)))

    def test_client_uses_scoped_bearer_token_and_worker_origin(self):
        client = agent.Client({"api": agent.API, "token": "a" * 64})
        with patch("urllib.request.urlopen", return_value=FakeResponse()) as opened:
            self.assertEqual(client.call("GET", "/v1/intake/jobs"), {"job": None})
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, agent.API + "/v1/intake/jobs")
        self.assertEqual(request.get_header("Authorization"), "Bearer " + "a" * 64)

    def test_report_limit_is_two_mib(self):
        self.assertEqual(agent.LIMIT, 2 * 1024 * 1024)

if __name__ == "__main__":
    unittest.main()

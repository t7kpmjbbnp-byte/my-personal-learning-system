import hashlib
import unittest
from pathlib import Path

from agent import json_bytes, natural_page_number, sha256_file


class AgentUtilityTests(unittest.TestCase):
    def test_json_preserves_vietnamese_and_is_compact(self):
        encoded = json_bytes({"text": "Đau bụng vùng thượng vị"})
        self.assertIn("thượng vị".encode("utf-8"), encoded)
        self.assertNotIn(b"\\u", encoded)

    def test_natural_page_order_key(self):
        self.assertEqual(natural_page_number(Path("page-12.png")), 12)
        self.assertEqual(natural_page_number(Path("page-2.png")), 2)

    def test_sha256_file(self):
        path = Path(__file__).with_name("fixture.tmp")
        try:
            path.write_bytes(b"synthetic only")
            self.assertEqual(sha256_file(path), hashlib.sha256(b"synthetic only").hexdigest())
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()

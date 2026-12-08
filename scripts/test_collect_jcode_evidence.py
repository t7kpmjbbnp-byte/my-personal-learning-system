import hashlib
import tempfile
import unittest
from pathlib import Path

from collect_jcode_evidence import ALLOWED_SOURCES, collect

class EvidenceCollectorTests(unittest.TestCase):
    def test_collects_only_allowlisted_sources_with_real_line_numbers_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixtures = ('alpha\nbeta\n', 'gamma\n')
            for name, body in zip(ALLOWED_SOURCES, fixtures):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(body, encoding='utf-8')
            result = collect(root)
            self.assertIn('0001 | alpha', result)
            self.assertIn('0002 | beta', result)
            self.assertIn('0001 | gamma', result)
            for name in ALLOWED_SOURCES:
                raw = (root / name).read_bytes()
                self.assertIn(hashlib.sha256(raw).hexdigest(), result)
            self.assertEqual(result.count('## SOURCE '), 2)

    def test_missing_canonical_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                collect(Path(tmp))

if __name__ == '__main__':
    unittest.main()
import unittest

from agent import AgentError, build_page_report, json_bytes


def fixture_manifest():
    return {
        "source_id": "SRC-0123456789ABCDEF",
        "title": "Synthetic Vietnamese fixture",
        "original_asset": {"name": "fixture.pdf", "sha256": "a" * 64},
        "ingestion_status": "needs_review",
        "coverage": {"expected_units": 2, "extracted_units": 2, "verified_units": 0, "failed_units": 0},
        "metadata": {"pdf_profile": "mixed"},
        "extraction_runs": [{"method": "native_parser+ocr_fallback"}],
    }


def fixture_units():
    return [
        {
            "unit_id": "P2", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "text", "content": "Trang hai",
            "locator": {"kind": "page", "page": 2},
        },
        {
            "unit_id": "P1", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "text", "content": "Thượng vị",
            "locator": {"kind": "page", "page": 1},
        },
        {
            "unit_id": "FIG1", "source_id": "SRC-0123456789ABCDEF", "source_version": "a" * 64,
            "content_type": "figure", "content": {"asset_path": "assets/figure.png"},
            "locator": {"kind": "page", "page": 1},
        },
    ]


class AgentContractTests(unittest.TestCase):
    def test_json_preserves_vietnamese(self):
        encoded = json_bytes({"text": "Đau bụng vùng thượng vị"})
        self.assertIn("thượng vị".encode("utf-8"), encoded)
        self.assertNotIn(b"\\u", encoded)

    def test_pages_are_ordered_and_figures_flagged_for_review(self):
        pages, metadata = build_page_report(fixture_manifest(), fixture_units(), 2, "b" * 64)
        self.assertEqual([page["pageNumber"] for page in pages], [1, 2])
        self.assertIn("Thượng vị", pages[0]["text"])
        self.assertIn("NEEDS VISUAL REVIEW", pages[0]["text"])
        self.assertEqual(pages[1]["text"], "[P2]\\nTrang hai")
        self.assertEqual(metadata["transportSourceSha256"], "b" * 64)
        self.assertEqual(metadata["coverage"]["verified_units"], 0)

    def test_source_version_mismatch_fails_closed(self):
        units = fixture_units()
        units[0]["source_version"] = "c" * 64
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), units, 2, "b" * 64)

    def test_page_count_mismatch_fails_closed(self):
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), fixture_units(), 3, "b" * 64)

    def test_duplicate_unit_id_fails_closed(self):
        units = fixture_units()
        units.append(dict(units[0]))
        with self.assertRaises(AgentError):
            build_page_report(fixture_manifest(), units, 2, "b" * 64)


if __name__ == "__main__":
    unittest.main()

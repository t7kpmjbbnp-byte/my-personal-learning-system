import unittest

from dropbox_source_watcher import (
    is_source_file,
    notion_properties,
    source_code_for,
    source_type_for,
)


class SourceIdentityTests(unittest.TestCase):
    def test_same_dropbox_revision_has_stable_identity(self):
        self.assertEqual(source_code_for("id:abc", "rev1"), source_code_for("id:abc", "rev1"))

    def test_new_revision_gets_new_identity(self):
        self.assertNotEqual(source_code_for("id:abc", "rev1"), source_code_for("id:abc", "rev2"))

    def test_file_id_is_not_exposed_in_source_code(self):
        code = source_code_for("id:private-dropbox-id", "rev1")
        self.assertNotIn("private-dropbox-id", code)
        self.assertTrue(code.startswith("SRC-DBX-"))

    def test_ocr_output_folders_are_not_reingested(self):
        source = {".tag": "file", "id": "id:a", "rev": "r1", "name": "scan.pdf",
                  "path_lower": "/file anh de noi/scan.pdf"}
        generated = {**source, "path_lower": "/file anh de noi/sach_troi_ocr_auto/scan.pdf"}
        self.assertTrue(is_source_file(source))
        self.assertFalse(is_source_file(generated))


class SourceMetadataTests(unittest.TestCase):
    def test_supported_type_mapping(self):
        self.assertEqual(source_type_for("lecture.pptx"), "Bài giảng")
        self.assertEqual(source_type_for("scan.pdf"), "PDF")
        self.assertEqual(source_type_for("notes.docx"), "Khác")
        self.assertEqual(source_type_for("table.xlsx"), "Khác")

    def test_new_record_is_provisional_and_does_not_claim_ocr(self):
        entry = {
            "id": "id:secret",
            "rev": "rev123",
            "name": "de-thi.pdf",
            "path_display": "/File Ảnh Đề Nội/de-thi.pdf",
            "size": 1024,
            "content_hash": "dropbox-hash",
            "server_modified": "2026-12-01T00:00:00Z",
        }
        props = notion_properties(entry, "/File Ảnh Đề Nội", "SRC-DBX-ABC", "2026-12-01T00:00:00Z")
        self.assertEqual(props["Trạng thái tiếp nhận"]["select"]["name"], "Chưa tiếp nhận")
        self.assertEqual(props["Quyền sử dụng"]["select"]["name"], "Chưa xác nhận")
        self.assertEqual(props["Số trang đã kiểm chứng"]["number"], 0)
        note = props["Ghi chú"]["rich_text"][0]["text"]["content"]
        self.assertIn("No file bytes were downloaded", note)
        self.assertIn("have not run", note)
        self.assertNotIn("clinical_validation", props)


if __name__ == "__main__":
    unittest.main()

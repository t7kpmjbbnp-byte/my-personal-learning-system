# SÁCH TRỜI — Knowledge Source Engine

Phiên bản thiết kế: 0.1

## Mục tiêu
Tiếp nhận nguồn tri thức đa định dạng, trích xuất nội dung, giữ vị trí bằng chứng gốc, lập chỉ mục và hỗ trợ phân tích có dẫn chứng.

## Pipeline
1. Register: tạo source_id, metadata và fingerprint phiên bản.
2. Inspect: nhận diện định dạng, số trang/slide/thời lượng và chất lượng.
3. Extract: chọn adapter phù hợp (PDF text, OCR, image/vision, DOCX, slides, spreadsheet, web, audio/video transcript).
4. Normalize: chuyển kết quả về Source Unit chuẩn.
5. Index: lập chỉ mục theo đơn vị có ngữ cảnh và liên kết vị trí gốc.
6. Analyze: hỏi đáp, tóm tắt, phân loại, so sánh và tổng hợp.
7. Verify: kiểm tra độ bao phủ, dẫn chứng, lỗi trích xuất và mâu thuẫn.
8. Publish: chỉ đề xuất ghi vào Notion sau kiểm duyệt.
9. Connect: liên kết tri thức đã duyệt với chủ đề/bài học và bản đồ vũ trụ.

## Nguyên tắc an toàn dữ liệu
- Bản gốc bất biến; mọi lần xử lý tạo extraction run/version riêng.
- Không coi OCR thành công là tri thức đã đầy đủ.
- Không tự tạo confidence score nếu adapter không cung cấp.
- Mọi câu trả lời quan trọng cần evidence locator.
- Phân biệt trích dẫn trực tiếp, tổng hợp suy luận và nội dung chưa đủ bằng chứng.
- Không tự động ghi đè hoặc xóa tri thức đã duyệt.
- Hỗ trợ quyền sử dụng, nguồn truy cập và ngày truy xuất.

## Chuẩn dữ liệu
- Source Manifest: `source-manifest.schema.json`.
- Source Unit: `source-unit.schema.json`.

## Mốc triển khai
- A: ảnh, PDF text, PDF scan; giữ page locator và báo cáo coverage.
- B: DOCX, PPTX, XLSX/CSV, website.
- C: audio/video transcript và timestamp.
- D: hỏi đáp đa nguồn, so sánh, phát hiện mâu thuẫn, citations.
- E: kiểm duyệt và publish vào Notion.

## Trạng thái
- Đã có local reader `reader.py` cho PDF có text, PDF scan (OCR fallback tùy chọn bằng Tesseract) và ảnh raster.
- Reader tạo manifest, Source Units, page-level coverage report và giữ ảnh nhúng thành asset có locator.
- Các đầu ra mặc định ở trạng thái `needs_review`/`unreviewed`; không tự xác minh y khoa và không ghi Notion.
- Chưa có giao diện upload, vector index, đồng bộ Notion, hỏi đáp đa nguồn hoặc kết nối trực tiếp manifest với giao diện vũ trụ.


## Knowledge map / Universe mapping

- Schema: `knowledge-map.schema.json`
- Example manifest: `maps/cls-tieuhoa-20261128.json`
- Stable universe IDs use the `ST-CLS-TIEUHOA-*` namespace; source note IDs remain the canonical references.
- The manifest maps all 37 Notion notes (N01–N37) into five document-topic groups and preserves Notion page URLs plus PDF page locators.
- Edges currently encode document hierarchy (`contains`) only. They do not imply clinical causality, indications, or learning prerequisites.
- `verification_status: in_progress` is intentionally retained until content review is complete.
- This is a data contract and mapping manifest, not yet a live front-end integration. The universe UI must load this manifest and resolve the stable node IDs before the map can be considered connected.

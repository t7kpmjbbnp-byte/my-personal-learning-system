# Checklist hardening cho workflow OCR Dropbox riêng tư

Ngày rà soát: 30/11/2026  
Phạm vi: static review workflow và hai script; không chạy workflow, không truy cập Dropbox, không đọc nội dung đề thi.

## Những gì đã quan sát

- Workflow khai báo `permissions: contents: read`.
- Token Dropbox được truyền vào bước OCR; token Notion chỉ truyền ở bước đồng bộ metadata.
- Script OCR chỉ in mã file/trạng thái/số trang và ghi chú “text withheld”; không thấy lệnh print trực tiếp token.
- Script Notion mô tả rõ chỉ ghi metadata, không ghi text câu hỏi, không cập nhật tiến trình học.
- Workflow cài Docling bằng pin package trực tiếp `docling==2.154.0`, chưa có full dependency lock/hash.
- GitHub Actions dùng tag major `actions/checkout@v4`, `actions/setup-python@v5`; apt cài Tesseract từ Ubuntu repository đang thay đổi.

## Rủi ro/điểm cần cải thiện (không phải bằng chứng compromise)

1. **Supply-chain reproducibility:** pin action theo full commit SHA đã review; lock toàn bộ Python dependency với hash; lưu SBOM.
2. **OS toolchain:** ghi lại phiên bản Ubuntu image, Tesseract, Vietnamese language data, Poppler/renderer nếu có; cân nhắc container image digest.
3. **Secret scope:** duy trì token theo từng step; Dropbox token chỉ có metadata/content scopes tối thiểu trên folder cần dùng; Notion integration chỉ chia sẻ đúng database.
4. **Log hygiene:** tiếp tục không log OCR text, TSV, raw file contents hoặc token; xem xét rút ngắn/chuẩn hóa raw API error body trong exception logs.
5. **File handling:** giữ temporary file trong thư mục tạm, giới hạn dung lượng/số ảnh/tổng bytes, cleanup khi exception, kiểm tra symlink/path và file type theo magic bytes.
6. **Network egress:** allow-list Dropbox API và Notion API; Docling/model dependencies không được tự tải từ domain không được phê duyệt.
7. **Retention:** artifact GitHub Actions không được lưu nội dung đề thi; nếu có artifact debug, đặt private, retention ngắn và chỉ metadata.
8. **Retry/idempotency:** giữ retry có giới hạn; kiểm tra upload overwrite và xử lý partial failure sao cho rerun không làm mất nguồn hoặc tạo metadata trùng.
9. **Human review:** OCR output chỉ là bản trích xuất; không tự chuyển câu hỏi sang ngân hàng đã duyệt, không mở đáp án trước khi nộp và không ghi mastery.

## Quyết định

- Không sửa workflow đang dùng, không đổi Docling pin, không chạy workflow.
- Tạo một PR hardening riêng chỉ sau khi người dùng duyệt kế hoạch và có regression baseline.
- Hiện tại chỉ ghi nhận static review; chưa kiểm thử quyền token, Dropbox/Notion thật, SBOM hoặc egress.

# Sơ đồ kiến trúc SÁCH TRỜI — bản thử nghiệm

Mở `sach-troi-system-overview.html` để xem sơ đồ tự chứa HTML + SVG, co giãn theo màn hình.

## Phạm vi và cách đọc
- Nét liền: luồng được thể hiện trong workflow hoặc hợp đồng kỹ thuật của repo.
- Nét đứt: luồng thủ công có người học tham gia.
- Dropbox metadata intake chỉ đăng ký metadata/revision, không tải nội dung và không OCR.
- Workflow `private-dropbox-exam-ocr.yml` đang bị khóa bằng `if: false`.
- Ứng dụng Pages lưu bản cục bộ trên từng trình duyệt; thao tác đồng bộ là chủ động, qua Cloudflare Worker tới Notion.
- ChatGPT được mô tả là trợ giảng theo yêu cầu, không phải dịch vụ đồng bộ nền.

## Nguồn đối chiếu
- `SACH-TROI-SYNC.md`
- `docs/SACH_TROI_SYNC_CONTRACT_V1.md`
- `04_SOURCE_ENGINE/README.md`
- `.github/workflows/knowledge-graph-pages.yml`
- `.github/workflows/dropbox-metadata-intake.yml`
- `.github/workflows/private-dropbox-exam-ocr.yml`
- `sync-worker/src/index.js`

## Giới hạn
Đây là sơ đồ tĩnh được tổng hợp từ tài liệu và mã nguồn trong repository. Nó không chứng minh mọi dịch vụ đang hoạt động ở thời điểm xem sơ đồ. Cần kiểm tra runtime riêng trước khi thay nhãn “được cấu hình” thành “đang vận hành”.

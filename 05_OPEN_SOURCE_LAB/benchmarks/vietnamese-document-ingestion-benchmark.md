# Bộ benchmark tổng hợp tiếng Việt cho tiếp nhận tài liệu

Ngày lập: 30/11/2026  
Trạng thái: đã có baseline Tesseract tổng hợp 3 trang (round 3); renderer PDF/PNG cho 5 fixture được bổ sung trong PR #105 nhưng chưa xác minh CI/artifact của thay đổi mới; chưa chạy Docling hoặc benchmark đủ toàn bộ ma trận 6 fixture.

## Mục đích

So sánh baseline OCR hiện tại với Docling; sau đó đánh giá PageIndex ở tác vụ định vị thông tin theo trang/mục lục. Tất cả dữ liệu dưới đây phải được tạo mới, không sao chép câu hỏi, ảnh, PDF, nội dung bệnh án hoặc tài liệu có bản quyền từ kho SÁCH TRỜI.

## Bộ fixture đề xuất

| ID | Loại | Nội dung tổng hợp | Ground truth cần lưu |
| --- | --- | --- | --- |
| VN-DOC-01 | Văn bản | Một trang tiếng Việt có dấu, tiêu đề, đoạn văn, số liệu và ký hiệu y khoa giả lập | Văn bản chuẩn UTF-8, thứ tự đoạn, trang |
| VN-DOC-02 | Bảng | Bảng 5 cột x 6 dòng, có ô gộp, dấu phẩy thập phân, đơn vị và ô trống | CSV chuẩn, vị trí ô, header |
| VN-DOC-03 | Hình/nhãn | Hình sơ đồ tự vẽ với 8 nhãn tiếng Việt, mũi tên và chú thích | Danh sách nhãn, bounding boxes, quan hệ chú thích |
| VN-DOC-04 | Scan nhiễu | 2 trang ảnh tổng hợp, nghiêng nhẹ, độ tương phản thấp, font serif | Transcript chuẩn, CER/WER |
| VN-DOC-05 | Cấu trúc dài | Tài liệu 8 trang có mục lục, heading nhiều cấp, bảng ở trang 4 và hình ở trang 7 | Cây heading, vị trí trang của từng mục |
| VN-DOC-06 | Ký hiệu | Công thức, chỉ số trên/dưới, đơn vị, dấu ±, ≥, ≤, %, g/dL, mm³ | Chuỗi ký hiệu chuẩn và cách chuẩn hóa được chấp nhận |

## Chỉ số đo

1. OCR: Character Error Rate (CER), Word Error Rate (WER), tỷ lệ mất dấu tiếng Việt.
2. Cấu trúc: độ đúng heading, thứ tự đọc, hàng/cột bảng, ô gộp, chú thích hình.
3. Provenance: độ đúng số trang cho từng đoạn/bảng/hình; không chấp nhận trích dẫn không có trang nguồn.
4. Hiệu năng: thời gian xử lý, peak RAM, CPU time, dung lượng model/cache.
5. Quyền riêng tư: số kết nối mạng, domain đích, file được đọc/ghi, model download và retention.
6. Khả năng lặp lại: cùng input/config/version phải cho kết quả tương đương; lưu SHA-256 input/output và cấu hình.

## Tiêu chí chấp nhận đề xuất (chưa được phê duyệt)

- CER tiếng Việt <= 2% trên văn bản sạch; <= 8% trên scan nhiễu.
- Không mất hàng/cột hoặc hoán đổi thứ tự ô trong bảng kiểm tra.
- 100% trích dẫn đoạn/bảng/hình phải có page index hợp lệ.
- Không có kết nối ngoài ngoài danh sách được cho phép; mặc định chặn network trong giai đoạn parser-only.
- Không ghi file ngoài thư mục sandbox; không thực thi plugin/tool từ nội dung tài liệu.
- Có báo cáo phiên bản, dependency lock, SBOM, model hash/license và cấu hình đầy đủ.

Các ngưỡng trên là mục tiêu thử nghiệm để thảo luận, không phải kết quả đo hay cam kết chất lượng.

## Quy trình thử nghiệm

1. Tạo fixture bằng script nội bộ thuần, rà soát nội dung để bảo đảm hoàn toàn tổng hợp.
2. Lưu ground truth riêng, chỉ người đánh giá giữ quyền sửa.
3. Chạy baseline hiện tại trên bản sao fixture; lưu output và cấu hình.
4. Chỉ khi có sandbox, dependency lock, SBOM và security gate được duyệt mới cài/chạy Docling.
5. So sánh theo từng fixture; không dùng một điểm tổng hợp để che lỗi bảng, trang hoặc dấu tiếng Việt.
6. PageIndex chỉ được thử sau khi kiểm tra issue bảo mật #585/#584, giới hạn retry/timeout và egress; chỉ so sánh định vị trang/mục lục.
7. Lưu kết quả và quyết định human review; không tự động ghi vào tiến trình học hoặc Question Bank.

## Cổng dừng

Dừng ngay nếu phát hiện truy cập mạng ngoài allow-list, ghi file ngoài sandbox, thực thi nội dung tài liệu, vòng lặp không giới hạn, thiếu provenance trang, hoặc gửi dữ liệu sang provider chưa được phê duyệt.

## Trạng thái

- [x] Thiết kế fixture và ground truth.
- [x] Xác định chỉ số và ngưỡng mục tiêu ban đầu.
- [x] Tạo PDF tổng hợp 3 trang deterministic và chạy Tesseract Vietnamese baseline 2 lần giống nhau (round 3; chi tiết trong `results/2026-12-01-tesseract-vietnamese-round3.md`).
- [ ] Xác minh CI và artifact PDF/PNG của renderer 5 fixture mới trong PR #105.
- [ ] Mở rộng fixture PDF/PNG cho scan nhiễu 2 trang, tài liệu 8 trang, merged-cell tables và kiểm thử symbol-heavy riêng.
- [x] Đo baseline OCR cho round 3: prose CER/WER 0%, table exact cells 20/20, page provenance 3/3, runtime 3.584–3.877 s; diagram labels 0/3 (known failure). Đây là kết quả nhỏ, không phải acceptance toàn bộ.
- [ ] Hoàn tất SBOM/dependency/license/security review cho engine OCR. Upstream Tesseract 5.5.5 (commit `4292f6890aa86ef64eba32090358f40f69dd6d28`) là ứng viên build mới, chưa được duyệt; không dùng Debian Bookworm 5.3.0-2.
- [ ] Chạy Docling trong sandbox đã duyệt.
- [ ] Xem xét PageIndex sau khi xử lý các cổng bảo mật.


## PDF/PNG renderer và Tesseract candidate — 2026-12-01

- PR #105 bổ sung `benchmarks/scripts/render_synthetic_fixtures.py`: chỉ đọc fixture đã kiểm tra trong repo; tạo PDF cho VN-DOC-01/02/03/05/06; raster hóa từng trang thành PNG bằng Poppler; đối chiếu page count với ground truth; tạo manifest SHA-256 và thông tin renderer/font.
- Workflow `test-synthetic-renderer.yml` chạy riêng, không gọi OCR, không dùng Dropbox/Notion/private data. CI mới và artifact render vẫn cần được xác minh bằng run ID trước khi đánh dấu hoàn tất.
- Tesseract 5.5.5 được phát hành ngày 26/11/2026 và upstream release notes ghi nhận sửa 9 security advisories. Đây là ứng viên để nghiên cứu build; không phải phê duyệt sử dụng. Cần khóa source commit, native dependencies, SBOM/CVE, license, sandbox và benchmark synthetic.
- Private Dropbox OCR tiếp tục hard-disabled; không tạo/đưa secret Dropbox vào workflow và không xử lý tài liệu thật.

# SÁCH TRỜI 2.0 — MASTER PLAN

**Ngày lập:** 2026-12-02  
**Mục đích:** Nguồn điều phối trung tâm cho ChatGPT, các AI agent và người phát triển SÁCH TRỜI.

## 1. Tầm nhìn

SÁCH TRỜI là hệ sinh thái tri thức cá nhân gồm:
1. **Knowledge Universe:** bản đồ tri thức trực quan.
2. **Learning Engine:** học, giải thích, ghi nhớ, kiểm tra và vận dụng.
3. **Knowledge & Source Engine:** tài liệu, OCR, source maps và truy xuất nguồn.
4. **Multi-Agent Intelligence:** agent chuyên môn, Orchestrator và phản biện.
5. **Personal Data & Sync:** lịch sử, tiến độ, backup và đồng bộ.

## 2. Nguyên tắc học tập bất biến

- Người học tự chọn chủ đề/nhánh; không ép học tuần tự.
- Phải có bằng chứng học và kiểm tra năng lực trước khi tăng cấp.
- Năm cấp độ ánh sáng thể hiện mức thành thạo.
- Quên làm giảm ánh sáng; quá ba lần quên thì phải học lại theo quy tắc đã thống nhất.
- Lưu thành tích và lịch sử; không tự động xóa/reset.
- Phân biệt đã học, đã luyện tập và đã kiểm tra.
- Tất cả câu hỏi học mới phải là trắc nghiệm nhiều lựa chọn theo tình huống lâm sàng/đánh giá năng lực; không chuyển sang tự luận.
- Socratic Tutor: mỗi lượt một câu hỏi định hướng; gợi ý trước khi tiết lộ; chỉ giải thích trực tiếp sau khoảng 2–3 lần chưa giải được; đánh giá bằng chứng năng lực và ghi nhận lỗi.

## 3. Chương trình và thứ tự ưu tiên

### P0 — Project Intelligence / Audit
- Kiểm tra tất cả repository được liên kết và xác định repo nào thực sự thuộc hệ SÁCH TRỜI.
- Kiểm tra branches, commits, PR, issues, GitHub Actions, Pages, cấu trúc, dependencies và tài liệu bàn giao.
- Đối chiếu trạng thái thật với Registry; ghi rõ nguồn, thời điểm và mức tin cậy.
- Lập backlog không trùng lặp; không thay đổi production trong giai đoạn kiểm toán.

### P1 — Learning Engine
- Kiểm chứng năm cấp độ ánh sáng, điều kiện tăng/giảm cấp và học lại.
- Kiểm chứng Event Log, lưu lịch sử và khôi phục.
- Kiểm chứng Socratic Tutor và phân biệt học/kiểm tra.
- Dùng test data cô lập; không tạo dữ liệu học giả trong hồ sơ người học.

### P2 — Knowledge Architecture / Source Maps
- Điều tra và xử lý coupling từng phát sinh từ PR #61.
- Tách “Triệu chứng học tiêu hóa – Nội cơ sở” thành hệ sao độc lập với CLS Tiêu hóa.
- Mỗi hệ có định danh, source map và dữ liệu riêng; liên kết qua interface chuẩn khi cần.
- Bảo toàn toàn bộ dữ liệu, tiến độ và lịch sử CLS.
- Kiểm tra `cls_tieu_hoa_source_map.json` và `sourceLinksMarkup`.

### P3 — Knowledge Universe / 3D
- Ưu tiên iPhone, tương thích Windows laptop.
- Kiểm tra ba cảnh, hitboxes, quỹ đạo, khoảng cách hành tinh/vệ tinh, camera, fullscreen và điều khiển cảm ứng/chuột.
- Tối ưu FPS, tải tài nguyên và chuyển động; không hy sinh khả năng thao tác để đổi lấy hiệu ứng.

### P4 — Knowledge & Source Engine
- Chuẩn hóa tiếp nhận tài liệu, OCR, trang nguồn và truy xuất.
- Benchmark Tesseract, PaddleOCR, Docling và giải pháp mã nguồn mở phù hợp trên cùng bộ dữ liệu.
- Đánh giá riêng văn bản, bảng, sơ đồ; không suy rộng kết quả mẫu thành độ chính xác tổng quát.
- Chỉ thay công nghệ khi benchmark lặp lại chứng minh lợi ích.

### P5 — Multi-Agent Intelligence
- Xác định vai trò agent: Repository Auditor, Learning Engine, Knowledge Architect, UI/3D, OCR/Source, QA và Reviewer.
- Một coordinator có thẩm quyền điều phối; tránh cài nhiều framework trùng vai trò.
- Mỗi nhiệm vụ có scope, đầu ra, tiêu chí nghiệm thu, giới hạn quyền và nhật ký.
- Agent làm trên branch riêng; CI và review độc lập trước merge.

## 4. Quy trình chuẩn cho mọi nhiệm vụ

1. Làm rõ mục tiêu và phạm vi.
2. Khảo sát repository, công cụ có sẵn và giải pháp mã nguồn mở.
3. Kiểm tra giấy phép, chi phí, tài nguyên và khả năng chạy Windows/iPhone.
4. Tái sử dụng Issue hiện có nếu cùng phạm vi; nếu cần tạo task mới, cấp `Task-ID` duy nhất, đúng một assignee chịu trách nhiệm, scope/paths, tiêu chí nghiệm thu, test/evidence và next action.
5. Giao agent phù hợp; ghi session/run ID có thể kiểm chứng. Nếu nền tảng không hỗ trợ chạy agent, ghi rõ blocker thay vì tuyên bố đã giao.
6. Làm trên branch riêng; không làm trực tiếp trên `main`.
7. Chạy kiểm thử tự động và thủ công.
8. Review độc lập, kiểm tra diff và rủi ro dữ liệu.
9. Mở PR; không tự merge thay đổi rủi ro cao.
10. Nghiệm thu và cập nhật Issue/PR cùng bằng chứng; không tạo một task registry thứ hai ngoài GitHub Issues.

## 5. Bảo vệ dữ liệu và vận hành

**Cấm:** xóa/reset lịch sử học; fake dữ liệu; ghi đè dữ liệu người học trong thử nghiệm; deploy Worker hoặc thay đổi production không có phê duyệt; merge chưa kiểm thử; phụ thuộc dịch vụ trả phí chưa công khai và được duyệt; tuyên bố hoàn thành thiếu bằng chứng.

Mọi migration phải có backup, kế hoạch rollback và kiểm thử tương thích. Mọi tích hợp mới phải công khai chi phí cài đặt/vận hành/API và yêu cầu tài nguyên. Ưu tiên miễn phí, mã nguồn mở, chạy cục bộ.

## 6. Tiêu chuẩn báo cáo

Mỗi báo cáo phải nêu:
- Trạng thái: **Đã xác minh / Đang thực hiện / Chưa thực hiện**.
- Repository, branch, file, commit, issue/PR.
- Task-ID và assignee thực tế; session/run ID nếu tuyên bố có agent execution.
- Lệnh/test/CI và kết quả cụ thể.
- Rủi ro, giới hạn, dữ liệu bị tác động.
- Công việc tiếp theo và điều cần người dùng phê duyệt.

## 7. Khởi động

Bắt đầu bằng P0: kiểm kê repository và PR/branch hiện hữu, đối chiếu Registry, xác định repository nào thuộc SÁCH TRỜI và lập backlog. Sau P0 mới phân công implementation theo P1–P5. Không coi việc tạo issue, assignment, branch hay PR là bằng chứng agent đã thực thi.

## 8. Hướng dẫn cho mọi ChatGPT và agent

Trước khi làm việc:
1. Đọc `docs/PROJECT_GOVERNANCE.md`, file này và tài liệu bàn giao mới nhất.
2. Kiểm tra trạng thái repository hiện tại; không tin mù quáng vào báo cáo cũ.
3. Tìm Issue/PR đang mở để tránh trùng nhiệm vụ; giữ GitHub Issues là nguồn task chính thức.
4. Chỉ làm trong phạm vi được giao; bảo vệ dữ liệu và production.
5. Cập nhật Issue/PR bằng bằng chứng; không tự nhận đã hoàn tất khi chưa có CI/review phù hợp.

**Đích đến:** SÁCH TRỜI là hệ thống tri thức cá nhân có thể kiểm chứng, bảo toàn dữ liệu, vận hành an toàn và mở rộng có kiểm soát.

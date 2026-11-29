# Quy tắc đánh giá tiến trình từng phần của vệ tinh

## Quy tắc

- Mỗi lần đánh giá có bằng chứng cụ thể được phép ghi nhận mức tiến trình nguyên từ 0 đến 5; không bắt buộc phải đạt 5/5.
- Mức mới nhất được lưu vào `lesson.progress.level` và được dùng để tính độ sáng vệ tinh.
- Mỗi lần đánh giá nối thêm một mục vào `lesson.progress.history`; không ghi đè lịch sử cũ.
- Mỗi lần đánh giá đồng thời tạo một `satellite_assessment` event với mức trước/sau, nhiệm vụ, bằng chứng và cờ `partial`.
- Chỉ mức 5/5 đánh dấu `completed: true`. Mức 1–4 vẫn là tiến trình hợp lệ, chưa hoàn thành bài.
- Không đủ bằng chứng, bằng chứng trùng, hoặc mức ngoài khoảng 0–5 thì không thay đổi tiến trình.
- Đánh giá không tự động nâng cấp nếu không có bằng chứng. Người học/người đánh giá phải xác nhận mức mới.
- Việc đồng bộ phải giữ nguyên lịch sử và event ID; không tạo lại event khi retry.

## Cách tính độ sáng

`satelliteBrightness(lessons)` lấy trung bình mức `progress.level` của các vệ tinh, quy đổi ra phần trăm. Vì vậy một vệ tinh ở mức 2/5 sẽ đóng góp 40% mức sáng của chính vệ tinh đó ngay sau khi trạng thái được lưu.

## Phân biệt trạng thái

- **Tiến bộ từng phần:** mức 1–4, có lịch sử và event, `completed: false`.
- **Hoàn thành:** mức 5, có lịch sử và event, `completed: true`.
- **Chưa đủ bằng chứng:** không tạo thay đổi tiến trình.

## Lưu ý triển khai

Thay đổi mã nguồn chỉ có hiệu lực trên bản đồ sau khi PR được kiểm tra, hợp nhất và GitHub Pages triển khai thành công. Dữ liệu local của từng thiết bị cần được cập nhật qua ứng dụng và đồng bộ; không tự ý tạo lịch sử học giả.

# Tự động đồng bộ kết quả đánh giá SÁCH TRỜI

## Hành vi
- Khi người học ghi nhận đánh giá vệ tinh, ứng dụng lưu kết quả vào local state và append một Event Log event.
- Nếu thiết bị đang có phiên Cloud hợp lệ, ứng dụng đọc Revision hiện tại của Topic State, so sánh appRecord trên Cloud với bản ghi ngay trước đánh giá, rồi gửi các event chưa có qua endpoint đã xác thực POST /v1/events.
- Worker hiện có đã thực hiện idempotency theo Event ID, kiểm tra Revision, append Event Log và cập nhật Topic State. Không cần endpoint ghi mới cho luồng này.
- Nếu không đăng nhập, phiên hết hạn, dữ liệu Cloud không khớp hoặc API lỗi, dữ liệu vẫn giữ ở thiết bị và UI báo rõ chưa đồng bộ. Không âm thầm ghi đè dữ liệu từ thiết bị khác.
- Event kết quả 1–4/5 được phân loại "Điều chỉnh cấp" thay vì "Đánh giá đạt"; chỉ 5/5 mới được phân loại "Đánh giá đạt".

## Giới hạn quan trọng
Ứng dụng web không thể tự đọc nội dung cuộc trò chuyện ChatGPT. Người học vẫn phải chuyển bằng chứng/kết quả đánh giá sang giao diện SÁCH TRỜI và xác nhận mức 0–5. Sau xác nhận, phần đồng bộ lên Notion được tự động hóa khi đã đăng nhập Cloud. Khi offline hoặc chưa đăng nhập, kết quả chỉ nằm trên thiết bị cho đến khi đồng bộ.

## Bảo vệ dữ liệu
- Trước khi đẩy, đọc trạng thái Cloud và so sánh với bản ghi cục bộ trước khi đánh giá.
- Nếu khác biệt, dừng đồng bộ và giữ kết quả cục bộ để tránh ghi đè.
- Sử dụng Event ID và cơ chế idempotency/Revision sẵn có của Worker.
- Không thay đổi lịch sử cũ hoặc tự tạo kết quả học tập.

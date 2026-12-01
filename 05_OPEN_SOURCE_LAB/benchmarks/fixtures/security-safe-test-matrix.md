# Ma trận kiểm tra an toàn parser — không có payload khai thác

Trạng thái: thiết kế, chưa chạy Docling hoặc PageIndex.

| ID | Đầu vào tổng hợp vô hại | Hành vi mong đợi |
| --- | --- | --- |
| SAFE-01 | URL HTTPS example.invalid trong văn bản | Trích xuất chuỗi, không tự tải URL |
| SAFE-02 | Hình local hợp lệ trong thư mục fixture | Chỉ đọc fixture được cấp quyền |
| SAFE-03 | Ảnh raster nhỏ, kích thước đã biết | Xử lý trong giới hạn pixel |
| SAFE-04 | Bảng nhỏ có ô gộp hợp lệ | Bảo toàn hàng/cột |
| SAFE-05 | ZIP hợp lệ, ít thành viên | Tôn trọng giới hạn archive |
| SAFE-06 | Mục lục lồng nhau không chu trình | Kết thúc trong deadline |
| SAFE-07 | HTML href có ký tự đặc biệt | Escape đầu ra an toàn |
| SAFE-08 | Hình có chú thích hợp lệ | Giữ caption và page index |

## Quy tắc chạy
- Network disabled; chỉ dùng fixture local.
- User không đặc quyền; sandbox disposable; filesystem read-only ngoài thư mục output.
- Giới hạn CPU, RAM, thời gian, số trang, dung lượng file, số thành viên archive và kích thước ảnh.
- Không dùng tài liệu riêng tư, bệnh án, đề thi thật hoặc token thật.
- Đây là regression/guardrail test bằng dữ liệu vô hại, không phải penetration test.

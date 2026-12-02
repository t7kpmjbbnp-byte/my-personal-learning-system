# Windows private OCR agent

Tác nhân này chạy trên laptop Windows của chủ tài khoản. Nó chỉ nhận hồ sơ đã tải lên, tải file theo lease, OCR cục bộ bằng Tesseract và gửi báo cáo theo thứ tự trang. Không dùng API OCR/AI trả phí.

## Ranh giới bảo mật
- Mã ghép là bearer token 256-bit, chỉ hiển thị một lần. Chỉ nhập vào prompt ẩn; mã được lưu trong Windows Credential Manager, không nằm trong config/log.
- Không gửi token qua chat, GitHub, Notion hoặc ảnh chụp màn hình.
- Quyền chỉ gồm nhận việc, tải nguồn đang được lease, gia hạn lease và gửi OCR. Không được upload, đọc báo cáo, duyệt/từ chối hay truy cập tiến trình học.
- Có thể thu hồi mã ghép trên iPhone. Không ghi dữ liệu vào Topic State, Event Log, mastery, số lần quên hoặc lịch sử học.
- Báo cáo ở trạng thái NEEDS_REVIEW; chủ tài khoản phải kiểm tra trên iPhone. Duyệt nguồn không phải xác nhận y khoa.

## Thành phần miễn phí, chạy cục bộ
1. Windows 10/11 và Python 3.11+.
2. Tesseract OCR cho Windows, kèm dữ liệu tiếng Việt (vie) và tiếng Anh (eng).
3. Chạy cài thư viện: python -m pip install -r requirements.txt
4. PDF dùng PyMuPDF; ảnh JPG/PNG dùng Pillow; HEIC cần thêm pillow-heif. Thư viện `keyring` dùng Windows Credential Manager.

## Ghép nối
1. Đăng nhập SÁCH TRỜI trên iPhone, mở Nguồn tài liệu.
2. Tạo mã ghép laptop và chuyển riêng mã sang laptop. Không gửi mã cho ChatGPT.
3. Trên laptop, chạy: python windows-ocr-agent.py
4. Lần đầu nhập mã ở prompt ẩn. Mã được lưu trong Windows Credential Manager; `config.json` chỉ chứa API và ngôn ngữ OCR. Nếu nâng cấp từ bản cũ, agent tự chuyển mã khỏi config vào Credential Manager.
5. Để chạy một hồ sơ thử: python windows-ocr-agent.py --once
6. Dừng bằng Ctrl+C. Tùy chọn đường dẫn Tesseract: --tesseract "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"

## Giới hạn và kiểm tra
- PDF tối đa 25 MiB/50 trang; ảnh JPEG, PNG, HEIC là một trang.
- Đối chiếu byte count và SHA-256 trước OCR; PDF render cục bộ; báo cáo phải đúng thứ tự trang.
- Lease 5 phút được gia hạn mỗi 90 giây. Nếu mất lease, tác nhân dừng trước khi gửi kết quả.
- Báo cáo trên 2 MiB bị từ chối, không tự cắt nội dung.
- Đây là mã nguồn, chưa được cài hoặc chạy thử trên laptop thật. CI không chứng minh Tesseract đã cài, R2 đã cấu hình hay luồng iPhone-Windows đã hoạt động.

## Chưa triển khai production
Nếu Worker chưa có R2 binding, API sẽ trả source_intake_storage_not_configured. Chưa tạo bucket, chưa triển khai Worker và không thay đổi dữ liệu học. Chỉ thực hiện sau khi chủ tài khoản xem xét chi phí Cloudflare và chính sách lưu trữ rồi phê duyệt riêng.

export function describeWorkerFailure(error) {
  const message = error?.message || String(error || "Unknown error");

  if (error?.name === "AbortError") {
    return {
      value: "Hết thời gian",
      label: "Không xác minh được",
      kind: "warn",
      detail: "GET /health quá thời gian chờ. Điều này chưa đủ để kết luận Worker ngừng hoạt động; hãy thử lại hoặc mở health endpoint trực tiếp."
    };
  }

  if (error instanceof TypeError) {
    return {
      value: "Chưa xác minh",
      label: "Không xác minh được",
      kind: "warn",
      detail: "Trình duyệt không đọc được phản hồi /health. Có thể do CORS, kết nối mạng hoặc endpoint không truy cập được; dashboard không thể phân biệt các nguyên nhân này nên chưa kết luận Worker ngừng hoạt động."
    };
  }

  const httpStatus = message.match(/^HTTP (\d{3})$/);
  if (httpStatus) {
    const code = Number(httpStatus[1]);
    return {
      value: `HTTP ${code}`,
      label: "Endpoint trả lỗi",
      kind: "bad",
      detail: code === 403
        ? "Endpoint đã phản hồi nhưng từ chối yêu cầu. Cần kiểm tra cấu hình CORS/APP_ORIGIN; đây không phải bằng chứng Worker đã ngừng chạy."
        : `Endpoint đã phản hồi với HTTP ${code}. Cần kiểm tra phản hồi dịch vụ; không đồng nhất lỗi HTTP với lỗi kết nối từ trình duyệt.`
    };
  }

  return {
    value: "Chưa xác minh",
    label: "Không xác minh được",
    kind: "warn",
    detail: `Không đọc được /health: ${message}. Chưa đủ căn cứ kết luận Worker ngừng hoạt động.`
  };
}

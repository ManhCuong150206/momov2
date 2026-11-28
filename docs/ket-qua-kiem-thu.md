# Kết quả kiểm thử theo tiêu chí thành công

Chạy lúc 28/11/2026 14:17 trên `http://127.0.0.1:8769`.

| Tiêu chí | Kết quả | Chi tiết |
|---|---|---|
| SC-001 | Đạt | luồng mô phỏng → chat → ca → kết luận → thông báo mất 0.5s phía máy (ngân sách 1 phút còn ~60s cho thao tác người dùng). Cần 1 người chưa biết sản phẩm thử thật theo PDF hướng dẫn. |
| SC-002 | Đạt | giao dịch đến có cờ cảnh báo sau 345 ms (5/5 điều kiện). Độ đúng 5 điều kiện: xem backend/tests/test_stranger_rules.py. |
| SC-003 | Đạt | mau_wrong: CNN=wrong(1.00) OCR=236 ký tự mức=high 80.1 (0.5s); mau_threat: CNN=threat(1.00) OCR=300 ký tự mức=high 80.6 (0.5s); mau_fake_receipt: CNN=fake_receipt(1.00) OCR=163 ký tự mức=high 76.6 (0.4s); mau_normal: CNN=normal(1.00) OCR=143 ký tự mức=low 20.1 (0.4s) |
| SC-004 | Đạt | 4 ca mới, ca trực hiện tại 'afternoon', sai ca: không. Phân ca theo khung giờ: xem backend/tests/test_shift_assign.py. |
| SC-005 | Đạt | polling thấy kết luận sau 0.04s, SSE sau 0.02s |
| SC-006 | Đạt | 5 ca mới, lỗi tra SĐT/đồ thị: không |
| SC-007 | Đạt | đủ 5 báo cáo, có chỉ số yêu cầu và kết quả tập khác phân phối |
| SC-008 | Chưa kiểm đủ | hướng dẫn: 1 trang; slide: 10 trang; video: chưa có; zip: có |

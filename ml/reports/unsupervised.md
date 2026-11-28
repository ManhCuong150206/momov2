# Báo cáo mô hình không giám sát

> **Lưu ý:** Dữ liệu là dữ liệu mô phỏng (sinh bằng mẫu và quy tắc). Số liệu dưới đây chỉ phản ánh dữ liệu mô phỏng, không phản ánh hiệu năng ngoài thực tế.

## Isolation Forest (điểm bất thường giao dịch)
- Huấn luyện không dùng nhãn trên 4600 dòng. Điểm chuẩn hóa về 0-1 theo phân vị 5 và 99 của train.
- Kiểm tra phụ (nhãn không dùng khi huấn luyện): PR-AUC của điểm bất thường với nhãn lừa đảo trên test = 0.312. Tỉ lệ lừa đảo nền trên test = 0.183.

## K-Means (cụm tài khoản)
- 4 cụm trên 1246 tài khoản train. Cụm nghi ngờ (>= 50% tài khoản đồng bọn): [2].
| Cụm | Số tài khoản | Tỉ lệ tài khoản lừa đảo |
|---|---|---|
| 0 | 479 | 0.05 |
| 1 | 289 | 0.10 |
| 2 | 202 | 1.00 |
| 3 | 276 | 0.09 |

Trên 279 tài khoản test: precision 1.000, recall 0.655 khi coi cụm nghi ngờ là đồng bọn.

Nhóm đồng bọn thật trên hệ thống do thành phần liên thông đồ thị (giao dịch chung người nhận, thiết bị chung) cộng cụm K-Means cho nhân viên xem xét. Đây chỉ là gợi ý.

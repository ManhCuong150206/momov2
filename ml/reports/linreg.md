# Báo cáo Linear Regression (điểm rủi ro 0-100)

> **Lưu ý:** Dữ liệu là dữ liệu mô phỏng (sinh bằng mẫu và quy tắc). Số liệu dưới đây chỉ phản ánh dữ liệu mô phỏng, không phản ánh hiệu năng ngoài thực tế.

Nhãn `risk_score` là nhãn yếu do bộ mô phỏng sinh ra từ công thức có nhiễu (số điều kiện người lạ, độ gấp gáp, tần suất, số tiền, nhãn lừa đảo, nhiễu Gauss độ lệch 6). Vì vậy MAE thấp phản ánh việc mô hình học lại công thức mô phỏng, không phải độ chính xác với điểm rủi ro thật.

| Tập | Số dòng | MAE (điểm) |
|---|---|---|
| train | 4600 | 5.39 |
| val | 1080 | 5.32 |
| test | 1052 | 5.53 |

MAE của mô hình hằng số (dự đoán trung bình train) trên test: 21.02

## Hệ số (đặc trưng đã chuẩn hóa)
| Đặc trưng | Hệ số |
|---|---|
| urgency | 7.92 |
| txn_freq_24h | 5.12 |
| new_account | 4.28 |
| first_time | 4.20 |
| not_friend | 4.14 |
| not_in_contacts | 4.10 |
| no_prior_contact | 3.94 |
| log_amount | 2.42 |
| account_age_days | -0.69 |

# Tổng hợp đánh giá mô hình ScamShield

> **Dữ liệu là mô phỏng.** Mọi số liệu dưới đây chỉ phản ánh dữ liệu sinh bằng mẫu và quy tắc (PaySim chưa được tải, xem README). Không dùng để suy ra hiệu năng ngoài thực tế.

| Mô hình | Loại | Chỉ số chính (tập test mô phỏng) | Báo cáo |
|---|---|---|---|
| Logistic Regression (TF-IDF + đặc trưng giao dịch) | Có nhãn | Precision 0,972, Recall 0,896, F1 0,932, PR-AUC 0,924 | [logreg.md](logreg.md) |
| Linear Regression (điểm 0-100) | Có nhãn liên tục | MAE 5,5 điểm (mô hình hằng số: 21,0) | [linreg.md](linreg.md) |
| CNN nhỏ (4 lớp ảnh) | Có nhãn | Accuracy 1,000 (bộ dữ liệu quá dễ, xem cảnh báo trong báo cáo) | [cnn.md](cnn.md) |
| Isolation Forest | Không nhãn | PR-AUC phụ 0,31 (tỉ lệ nền 0,18) | [unsupervised.md](unsupervised.md) |
| K-Means (4 cụm tài khoản) | Không nhãn | Cụm nghi ngờ: precision 1,00, recall 0,66 trên tài khoản test | [unsupervised.md](unsupervised.md) |

## Điều số liệu cho thấy và không cho thấy

1. **Tập khác phân phối (27 tin viết tay).** Logistic xếp hạng đúng (PR-AUC 1,0) nhưng xác suất thấp hơn ngưỡng chọn trên dữ liệu mô phỏng, nên recall tại ngưỡng đó bằng 0. Mô hình học mẫu câu của bộ sinh, chưa tổng quát hóa tốt sang cách diễn đạt mới. Vì vậy hệ thống dùng xác suất như một thành phần của điểm tổng chứ không phán quyết bằng ngưỡng cứng trên văn bản.
2. **CNN đạt 100%.** Mỗi lớp ảnh có dấu hiệu thị giác riêng do bộ sinh tạo ra (màu thanh tiêu đề, thẻ nhận tiền, bố cục biên lai). Kết quả chưa chứng minh mô hình đọc được ảnh thật.
3. **Linear Regression.** Nhãn điểm là nhãn yếu sinh từ công thức có nhiễu, nên MAE thấp phản ánh việc học lại công thức mô phỏng.
4. **Chia dữ liệu.** Theo tài khoản người gửi (nhóm đồng bọn đi cùng nhau). Tập test dùng mẫu tin nhắn giữ riêng, giảm rò rỉ do mẫu giống nhau.

## Điểm tổng (pipeline)

Trọng số trong `config.yaml`: logreg 0,35, linear 0,25, cnn 0,15, anomaly 0,10, phone 0,15. Khi một thành phần không có dữ liệu (ví dụ chưa có ảnh), trọng số được chuẩn hóa lại trên các thành phần còn lại. Ngưỡng: Thấp dưới 35, Trung bình 35-65, Cao trên 65. SĐT trong danh sách đen thì tự động mức Cao.

Kết quả thử với 6 tình huống mẫu (điểm tổng, mức):

| Tình huống | Điểm | Mức |
|---|---|---|
| Người lạ + tin "chuyển nhầm" | 79,3 | Cao |
| Người lạ, chỉ có ghi chú chuyển khoản của kịch bản mô phỏng | 78,2 | Cao |
| Người lạ mua hàng, nội dung bình thường | 49,8 | Trung bình |
| Bạn bè, nội dung bình thường | 21,2 | Thấp |
| Người lạ + ảnh loại "chuyển nhầm" (chưa có OCR) | 70,4 | Cao |
| Tin viết tay khác mẫu, tài khoản cũ | 68,7 | Cao |

Các ngưỡng chưa chỉnh theo dữ liệu thật vì không có dữ liệu thật. Người nhận giao dịch "người lạ" nhưng bình thường (mua hàng) đang ở mức Trung bình: đây là hành vi có chủ đích, để người dùng được nhắc thận trọng.

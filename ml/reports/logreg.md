# Báo cáo Logistic Regression (phân loại lừa đảo)

> **Lưu ý:** Dữ liệu là dữ liệu mô phỏng (sinh bằng mẫu và quy tắc). Số liệu dưới đây chỉ phản ánh dữ liệu mô phỏng, không phản ánh hiệu năng ngoài thực tế.

- Dữ liệu: 4600 train / 1080 val / 1052 test dòng. Chia theo tài khoản người gửi (nhóm đồng bọn đi cùng nhau); tập test dùng mẫu tin nhắn giữ riêng.
- Ngưỡng quyết định (chọn F1 cao nhất trên val): 0.792
- Tỉ lệ lừa đảo: train 0.23, test 0.18. Có nhiễu nhãn 2%.

| Tập | Precision | Recall | F1 | PR-AUC | Ma trận nhầm lẫn [[TN,FP],[FN,TP]] |
|---|---|---|---|---|---|
| val | 0.986 | 0.933 | 0.959 | 0.953 | [[763, 4], [21, 292]] |
| test | 0.972 | 0.896 | 0.932 | 0.924 | [[855, 5], [20, 172]] |
| ood | 0.000 | 0.000 | 0.000 | 1.000 | [[14, 0], [13, 0]] |

**Tập OOD** gồm 27 tin nhắn viết tay, khác mẫu sinh. Đây là phép thử giới hạn: số mẫu nhỏ nên sai số lớn. PR-AUC cao nhưng recall thấp nghĩa là mô hình xếp hạng tin lừa đảo cao hơn tin bình thường, nhưng xác suất thấp hơn ngưỡng chọn trên dữ liệu mô phỏng (tin viết tay khác mẫu, đặc trưng giao dịch lấy giá trị trung bình). Mô hình không nên dùng ngưỡng cứng trên văn bản lạ; hệ thống dùng xác suất như một thành phần của điểm tổng.

## Hệ số lớn nhất (đẩy về lừa đảo)
| Đặc trưng | Hệ số |
|---|---|
| word__tien tien | 0.949 |
| num__txn_freq_24h | 0.762 |
| word__nghin minh | 0.582 |
| word__lai | 0.562 |
| word__ck | 0.514 |
| word__ban gui | 0.384 |
| num__new_account | 0.376 |
| word__tra lai | 0.369 |
| word__khong | 0.355 |
| char__ l | 0.354 |
| char__la | 0.353 |
| char__ la | 0.353 |
| char__ai  | 0.345 |
| word__trieu chia | 0.343 |
| word__nham | 0.336 |
| word__khoan | 0.331 |
| char__ kho | 0.319 |
| char__lai | 0.31 |
| char__ lai | 0.31 |
| char__ kh | 0.307 |

## Hệ số âm nhất (đẩy về bình thường)
| Đặc trưng | Hệ số |
|---|---|
| word__hang | -0.473 |
| word__don | -0.473 |
| word__nay | -0.417 |
| word__hom | -0.416 |
| word__so so | -0.413 |
| word__cam on | -0.409 |
| word__cam | -0.406 |
| word__on | -0.383 |
| word__dien thang | -0.381 |
| word__dien | -0.381 |

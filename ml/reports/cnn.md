# Báo cáo CNN (phân loại ảnh chụp màn hình)

> **Lưu ý:** Dữ liệu là dữ liệu mô phỏng (sinh bằng mẫu và quy tắc). Số liệu dưới đây chỉ phản ánh dữ liệu mô phỏng, không phản ánh hiệu năng ngoài thực tế.

- Kiến trúc: 4 khối Conv-BN-ReLU-MaxPool, ảnh xám 96x160, 75,940 tham số.
- Dữ liệu: 1600 train / 400 val / 400 test ảnh. Tập test dùng mẫu chữ giữ riêng.
- Accuracy: val tốt nhất 1.000, **test 1.000**

## Ma trận nhầm lẫn (hàng = thật, cột = dự đoán)
| thật \ dự đoán | threat | wrong | fake_receipt | normal |
|---|---|---|---|---|
| threat | 100 | 0 | 0 | 0 |
| wrong | 0 | 100 | 0 | 0 |
| fake_receipt | 0 | 0 | 100 | 0 |
| normal | 0 | 0 | 0 | 100 |

## Quá trình huấn luyện
| Epoch | Loss (batch cuối) | Val acc |
|---|---|---|
| 1 | 0.000 | 1.000 |
| 2 | 0.000 | 1.000 |
| 3 | 0.000 | 1.000 |
| 4 | 0.000 | 1.000 |
| 5 | 0.000 | 1.000 |
| 6 | 0.000 | 1.000 |
| 7 | 0.000 | 1.000 |
| 8 | 0.000 | 1.000 |
| 9 | 0.000 | 1.000 |
| 10 | 0.000 | 1.000 |
| 11 | 0.000 | 1.000 |
| 12 | 0.000 | 1.000 |

Độ chính xác 100% là dấu hiệu bộ dữ liệu quá dễ: mỗi lớp có dấu hiệu thị giác riêng do bộ sinh ảnh tạo ra (màu thanh tiêu đề, thẻ nhận tiền, bố cục biên lai). Mô hình có thể đang học các dấu hiệu này thay vì nội dung. Vì vậy hệ thống không dùng nhãn CNN một mình, mà kết hợp với chữ OCR đưa qua mô hình văn bản.

Ảnh sinh bằng Pillow nên đơn giản hơn ảnh thật. Accuracy cao chưa chứng minh mô hình hoạt động tốt với ảnh chụp màn hình thật từ nhiều ứng dụng.

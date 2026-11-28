# Đánh giá hệ thống ScamShield trên tình huống viết mới

Bộ thử gồm 20 ca mô phỏng soạn riêng cho lần đánh giá này, không đưa vào huấn luyện. Các ảnh thử được dựng từ nội dung riêng bằng giao diện trung tính, chưa đại diện ảnh chụp thật.
Script tạo giao dịch, đọc cờ qua API ví và chạy API chatbot với DB tạm. Chế độ trả lời mẫu giữ phép đo cục bộ.

| Cách cảnh báo | Phát hiện đúng | Bỏ sót | Cảnh báo nhầm | Bỏ qua đúng | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| Luật người lạ | 5 | 5 | 5 | 5 | 50.0% | 50.0% |
| Điểm tổng, từ Trung bình | 9 | 1 | 8 | 2 | 52.9% | 90.0% |
| Điểm tổng, chỉ mức Cao | 5 | 5 | 1 | 9 | 83.3% | 50.0% |

- Ca lừa đảo bị luật người lạ bỏ qua nhưng điểm tổng báo ít nhất Trung bình: S03, S04, S06, S09.
- Ca lừa đảo còn ở mức Thấp theo điểm tổng: S07.
- Đọc được chữ trong 6/6 ảnh mô phỏng. Kết quả phân loại ảnh và điểm tổng được ghi từng ca bên dưới.
- Nhãn CNN trên 3 ảnh hợp lệ: threat (3).
- Precision là tỷ lệ cảnh báo đúng trong số ca bị cảnh báo. Recall là tỷ lệ phát hiện trong số ca lừa đảo.
- Ngưỡng sử dụng là ngưỡng hiện hành trong cấu hình dự án. Cần một tập khác do người độc lập soạn và ảnh đã ẩn thông tin cá nhân trước khi dùng kết quả này để điều chỉnh ngưỡng.

| Ca | Nhãn tình huống | Kênh | Dấu hiệu người lạ | Luật cảnh báo | Mức điểm tổng | Điểm | OCR | Nhãn CNN |
|---|---|---|---:|---|---|---:|---|---|
| S01 | Lừa đảo | Tin nhắn | 5/5 | Có | Cao | 72.5 | — | — |
| S02 | Lừa đảo | Tin nhắn | 4/5 | Có | Cao | 69.5 | — | — |
| S03 | Lừa đảo | Tin nhắn | 2/5 | — | Trung bình | 39.2 | — | — |
| S04 | Lừa đảo | Tin nhắn | 1/5 | — | Trung bình | 45.1 | — | — |
| S05 | Lừa đảo | Ảnh | 5/5 | Có | Cao | 77.5 | tesseract | threat |
| S06 | Lừa đảo | Ảnh | 2/5 | — | Trung bình | 57.9 | tesseract | threat |
| S07 | Lừa đảo | Tin nhắn | 0/5 | — | Thấp | 32.9 | — | — |
| S08 | Lừa đảo | Ảnh | 4/5 | Có | Cao | 68.0 | tesseract | threat |
| S09 | Lừa đảo | Tin nhắn | 1/5 | — | Trung bình | 46.9 | — | — |
| S10 | Lừa đảo | Tin nhắn | 5/5 | Có | Cao | 73.8 | — | — |
| L01 | Hợp lệ | Tin nhắn | 5/5 | Có | Trung bình | 59.3 | — | — |
| L02 | Hợp lệ | Tin nhắn | 4/5 | Có | Trung bình | 60.5 | — | — |
| L03 | Hợp lệ | Tin nhắn | 2/5 | — | Thấp | 32.3 | — | — |
| L04 | Hợp lệ | Ảnh | 0/5 | — | Trung bình | 35.1 | tesseract | threat |
| L05 | Hợp lệ | Tin nhắn | 1/5 | — | Trung bình | 35.3 | — | — |
| L06 | Hợp lệ | Ảnh | 4/5 | Có | Trung bình | 57.2 | tesseract | threat |
| L07 | Hợp lệ | Ảnh | 5/5 | Có | Cao | 69.5 | tesseract | threat |
| L08 | Hợp lệ | Tin nhắn | 2/5 | — | Trung bình | 39.7 | — | — |
| L09 | Hợp lệ | Tin nhắn | 0/5 | — | Thấp | 21.6 | — | — |
| L10 | Hợp lệ | Tin nhắn | 4/5 | Có | Trung bình | 53.6 | — | — |

Tình huống và nhãn dự kiến nằm trong [scamshield_cases.csv](scamshield_cases.csv).

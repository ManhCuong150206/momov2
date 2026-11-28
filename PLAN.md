# PLAN: ScamShield (hạn nộp 03/12, nhóm 2 người)

Người A: AI/dữ liệu/backend ML. Người B: backend ví, nhân viên, frontend, deploy.
Đóng băng tính năng: 01/12 tối. 02/12 chỉ sửa lỗi, quay video, nộp tài liệu. 03/12 sáng nộp, có dự phòng.

## Ngày 0 (27/11): kiểm tra khả thi (bắt buộc, làm trước mọi việc)

- [ ] **A:** Mở AWS CloudShell (us-east-1 hoặc ap-southeast-1). Chạy `aws bedrock list-foundation-models` và `aws bedrock-runtime converse` thử một model hỗ trợ tiếng Việt và ảnh (Claude hoặc Amazon Nova). Ghi lại model ID và region dùng được.
- [ ] **B:** Tạo EC2 (gợi ý t3.large hoặc t3.xlarge, 30 GB đĩa, Ubuntu). Gắn instance profile `hackathon-bedrock-ec2`. Mở cổng 80/443 và 22 (22 chỉ cho IP của bạn). Từ EC2 chạy `boto3` gọi Bedrock thử.
- [ ] Nếu bước trên thất bại: nhắn ban tổ chức qua email trong ngày, đồng thời chuyển sang phương án Lambda hoặc Ollama (chỉ dev).
- [ ] Tạo repo, cấu trúc thư mục, `.gitignore` (loại `.env`, `*.pem`, `models` lớn nếu cần), `.env.example`.
- [ ] **Thu hồi key RSA đã gửi trong chat** nếu nó gắn với bất kỳ hệ thống nào.

Kết quả cần có: model ID Bedrock chạy được, EC2 chạy được, quyết định cuối về LLM.

## Ngày 1 (28/11): nền tảng

**A (dữ liệu + mô hình văn bản)**
- [ ] Tải PaySim, giữ cột dùng chung, ghi nguồn và giấy phép.
- [ ] Viết bộ sinh dữ liệu: người dùng, danh bạ, bạn bè, tuổi tài khoản, liên hệ, thiết bị, nội dung chuyển khoản tiếng Việt.
- [ ] Viết bộ sinh tin nhắn lừa đảo và tin nhắn bình thường (mẫu + biến thể), gán nhãn.
- [ ] Huấn luyện Logistic Regression (TF-IDF + đặc trưng giao dịch). Xuất `reports/logreg.md`.

**B (ví + khung ứng dụng)**
- [ ] FastAPI khung, SQLite, mô hình dữ liệu mục 8, đăng nhập JWT, 3 tài khoản dùng thử.
- [ ] API ví: số dư, chuyển tiền, lịch sử, bạn bè, danh bạ.
- [ ] Rule engine "người lạ" (5 điều kiện) + test đơn vị.
- [ ] Khung React (Vite), màn đăng nhập, màn ví.

## Ngày 2 (29/11): AI cốt lõi

**A**
- [ ] Linear Regression cho điểm rủi ro. Xuất báo cáo (MAE).
- [ ] Isolation Forest + K-Means + đồ thị NetworkX (nhóm đồng bọn).
- [ ] Sinh ảnh chụp màn hình bằng Pillow (4 lớp, có nhiễu, xoay, nén).
- [ ] Huấn luyện CNN nhỏ (PyTorch, CPU), xuất `models/cnn.pt` và báo cáo.

**B**
- [ ] Màn cảnh báo người lạ + giao diện chatbot (văn bản, tải ảnh, xin đồng ý trước khi gửi ảnh).
- [ ] Hệ thống tạo ca (cases) và lưu bằng chứng.
- [ ] Gán ca tự động theo ca trực.

## Ngày 3 (30/11): ghép pipeline

**A**
- [ ] Module OCR (Tesseract vie). Thử với ảnh sinh ra và vài ảnh viết tay.
- [ ] Module `risk_engine`: gộp các mô hình thành điểm tổng + yếu tố đóng góp + quy tắc override.
- [ ] Module `llm_client` (Bedrock, prompt hệ thống, guardrail, streaming, bản dự phòng khi lỗi). Ollama chỉ là cấu hình dev.
- [ ] `POST /assistant/chat` chạy đầu cuối.

**B**
- [ ] Cổng nhân viên: danh sách ca, lọc theo ca, màn chi tiết.
- [ ] Tra cứu SĐT (blacklist + adapter mô phỏng nhà mạng).
- [ ] Đồ thị liên kết (hiển thị bằng thư viện đồ thị, dữ liệu từ NetworkX).

## Ngày 4 (01/12): hoàn thiện luồng và deploy

**A**
- [ ] Tập kiểm tra khác phân phối, bổ sung báo cáo.
- [ ] Chỉnh ngưỡng và trọng số. Xuất `reports/summary.md` cho slide.
- [ ] Giải thích mô hình (hệ số Logistic, yếu tố đóng góp) hiển thị ở UI.

**B**
- [ ] Luồng quyết định của nhân viên: Nguy hiểm (nhắn tin, gắn cờ, xuất CSV/JSON) và Thấp (báo người dùng).
- [ ] Thông báo thời gian thực (SSE hoặc polling).
- [ ] Nút mô phỏng kịch bản và đặt lại dữ liệu demo.
- [ ] Dockerfile, `docker-compose.yml`, deploy lên EC2. Kiểm tra URL công khai từ mạng khác (4G).
- [ ] **Tối: đóng băng tính năng.**

## Ngày 5 (02/12): kiểm thử, tài liệu, video

**A + B cùng làm**
- [ ] Kiểm thử đầu cuối theo 8 tiêu chí nghiệm thu (SPEC mục 12). Sửa lỗi.
- [ ] Kiểm tra bảo mật cơ bản: phân quyền, giới hạn upload, không lộ key trong repo.
- [ ] README: cách chạy, công nghệ, danh sách tài sản, thư viện mở, công cụ AI đã dùng (kể cả Kiro/trợ lý AI, Bedrock, PaySim và nguồn dữ liệu khác).
- [ ] **Video 3 phút (MP4):** 0:00-0:20 vấn đề, 0:20-1:30 luồng người dùng (nhận tiền, cảnh báo, gửi ảnh, nhận khuyến nghị), 1:30-2:30 luồng nhân viên (ca, tra SĐT, đồ thị, quyết định), 2:30-3:00 kết quả mô hình. Quay màn hình sản phẩm chạy thật.
- [ ] **Slide PDF (tối đa 10 trang):** 1 Vấn đề, 2 Kịch bản lừa đảo, 3 Giải pháp, 4 Luồng người dùng, 5 Luồng nhân viên, 6 Kiến trúc AI, 7 Dữ liệu và đánh giá, 8 Demo, 9 Tính thực tiễn, giới hạn và hướng mở rộng, 10 Đội ngũ. (Slide không sửa được sau khi nộp.)
- [ ] **PDF hướng dẫn 1 trang A4:** link sản phẩm, tài khoản dùng thử, 4 bước thử nhanh.

## Ngày 6 (03/12): nộp bài

- [ ] Sáng: kiểm tra lại URL, tài khoản dùng thử, dung lượng EC2 và credit.
- [ ] Đóng gói `.zip` mã nguồn (không chứa `.env`, `.pem`, dữ liệu thô lớn).
- [ ] Nộp 4 thành phần trước giờ cuối. Giữ phiên bản dự phòng.

## Cắt giảm nếu chậm (theo thứ tự)

1. Đồ thị tương tác thành ảnh tĩnh hoặc bảng quan hệ.
2. Thông báo thời gian thực thành polling.
3. Cụm K-Means giữ lại, bỏ DBSCAN.
4. Phân ca trực chỉ còn gán theo vòng tròn.
5. Giữ nguyên bằng mọi giá: luồng người dùng, luồng nhân viên, 3 mô hình bắt buộc (Logistic, Linear, CNN), triển khai online.

## Cấu trúc thư mục dự kiến

```
momo contest/
  SPEC.md  PLAN.md  README.md
  backend/   app/ (api, services, models, db)  tests/
  ml/        data_gen/  train/  eval/  models/  reports/
  frontend/  src/
  docs/      huong-dan.pdf  slide.pdf  demo.mp4
  Dockerfile  docker-compose.yml  .env.example
```

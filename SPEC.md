# SPEC: ScamShield, trợ lý chống lừa đảo "chuyển nhầm tiền"

Cuộc thi: MoMo Tech Contest (đề: chống lừa đảo). Hạn nộp: 03/12. Nhóm: 2 người.

## 1. Vấn đề

Kẻ lừa đảo chuyển tiền cho nạn nhân, rồi một tài khoản đồng bọn nhắn "chuyển nhầm" và yêu cầu trả tiền sang tài khoản khác. Nếu nạn nhân từ chối hoặc chậm, chúng đe dọa, vu khống, ép vay và tính lãi.

## 2. Mục tiêu

1. Cảnh báo người dùng ngay khi nhận tiền từ người lạ.
2. Chatbot AI đọc giao dịch, nội dung chuyển khoản, tin nhắn và ảnh chụp màn hình, rồi đưa ra mức rủi ro và hướng dẫn xử lý.
3. Chuyển ca bất thường sang nhân viên, để nhân viên xác minh nhanh và phản hồi lại người dùng trong app.
4. AI là thành phần cốt lõi: ML/DL tạo ra điểm rủi ro, không chỉ là tính năng phụ.

Ngoài phạm vi: tích hợp thật với MoMo, nhà mạng hay ngân hàng; tạm giữ hoặc hoàn tiền thật; app native.

## 3. Ràng buộc từ đề thi

| Yêu cầu | Cách đáp ứng |
|---|---|
| Sản phẩm chạy online, giám khảo tự dùng thử | Deploy trên AWS EC2, có URL công khai |
| AI là thành phần cốt lõi | Pipeline ML/DL + LLM quyết định điểm rủi ro |
| PDF hướng dẫn 1 trang A4 (link + tài khoản dùng thử) | `docs/huong-dan.pdf` |
| Mã nguồn .zip + README (cách chạy, công nghệ, tài sản, thư viện, công cụ AI) | README có mục "Tài sản và công cụ AI" |
| Slide PDF tối đa 10 trang | `docs/slide.pdf` |
| Video MP4 tối đa 3 phút, quay sản phẩm chạy thật | `docs/demo.mp4` |

## 4. Người dùng và tài khoản dùng thử

- **Người dùng ví** (`user_demo`): nhận tiền, nhận cảnh báo, chat với bot, gửi ảnh chụp màn hình.
- **Nhân viên** (`staff_demo_1`, `staff_demo_2`): xử lý ca theo ca trực.
- Có nút "Mô phỏng kịch bản lừa đảo" để giám khảo chạy thử trong vài giây, và nút "Đặt lại dữ liệu demo".

## 5. Chức năng

### 5.1 Ví mô phỏng (người dùng)
- Số dư, lịch sử giao dịch, danh bạ, danh sách bạn bè, chuyển tiền.
- Thông báo giao dịch đến.

### 5.2 Phát hiện "người lạ"
Mỗi giao dịch đến được chấm 5 điều kiện (mỗi điều kiện 0 hoặc 1):
1. Lần đầu chuyển cho người nhận.
2. Chưa kết bạn.
3. Không có trong danh bạ.
4. Tài khoản người gửi mới tạo (dưới 30 ngày, ngưỡng cấu hình được).
5. Chưa từng liên hệ qua bất kỳ hình thức nào (chat, cuộc gọi, giao dịch trước).

Số điều kiện thỏa đạt từ 3 trở lên (cấu hình được) thì hiện cảnh báo "người lạ" và mở chatbot.

### 5.3 Chatbot AI cho người dùng
- Đầu vào: thông báo giao dịch, nội dung chuyển khoản, tin nhắn người dùng dán vào, ảnh chụp màn hình.
- Xử lý ảnh: OCR (Tesseract tiếng Việt) lấy chữ, CNN phân loại loại ảnh.
- Đầu ra: mức rủi ro (Thấp, Trung bình, Cao), lý do dễ hiểu, hành động nên làm và không nên làm. Ví dụ: không tự chuyển lại tiền, giữ nguyên bằng chứng, liên hệ nhân viên qua app.
- Chatbot trả lời hội thoại tiếp theo bằng LLM, có hệ thống prompt và guardrail (không khẳng định chắc chắn, không bảo người dùng tự chuyển tiền).
- Nút "Gửi cho nhân viên kiểm tra" tạo ca (case). Ca Cao tự động được tạo.

### 5.4 Cổng nhân viên
- Danh sách ca theo ca trực (sáng 06-14, chiều 14-22, đêm 22-06). Hệ thống tự gán ca cho nhân viên đang trực, ít ca nhất trước.
- Sắp xếp theo mức rủi ro và thời gian chờ. Có trạng thái: Mới, Đang xử lý, Đã xong.
- Màn chi tiết ca gồm:
  - tóm tắt giao dịch và điểm rủi ro cùng các yếu tố đóng góp (giải thích mô hình)
  - bằng chứng: tin nhắn, ảnh, kết quả OCR
  - **tra cứu SĐT** người chuyển: danh sách đen nội bộ + adapter giả lập "nhà mạng/cơ quan chức năng"
  - **đồ thị liên kết tài khoản**: các tài khoản liên quan qua giao dịch, thiết bị, thời điểm tạo
  - nhóm đồng bọn do mô hình không giám sát gợi ý
- Hai kết luận:
  - **Nguy hiểm**: nhân viên nhắn tin hỗ trợ người dùng qua app và gắn cờ tài khoản. Sau đó nhân viên tự trích xuất giao dịch và làm việc với người chuyển (ngoài hệ thống, hệ thống chỉ xuất báo cáo CSV/JSON).
  - **Không nguy hiểm**: chatbot hiển thị "Độ nguy hiểm thấp" cho người dùng.
- Nhật ký hành động của nhân viên (audit log).

### 5.5 Thông báo thời gian thực
Người dùng nhận kết quả của nhân viên qua WebSocket hoặc SSE. Nếu không dùng được thì polling mỗi 3 giây.

## 6. Mô hình AI

| Mô hình | Loại | Đầu vào | Đầu ra | Vai trò |
|---|---|---|---|---|
| Logistic Regression | Có nhãn | TF-IDF (n-gram ký tự và từ) của tin nhắn + nội dung chuyển khoản, đặc trưng giao dịch | P(lừa đảo) | Phân loại chính |
| Linear Regression | Có nhãn (liên tục) | Đặc trưng giao dịch và hành vi (5 điều kiện người lạ, số tiền, tuổi tài khoản, tần suất, độ gấp gáp của tin nhắn) | Điểm rủi ro 0-100 | Điểm rủi ro liên tục, dùng để xếp hạng ca |
| CNN (PyTorch, nhỏ) | Có nhãn | Ảnh chụp màn hình | Lớp: tin đe dọa/đòi nợ, tin "chuyển nhầm", biên lai giả, bình thường | Nhận dạng loại ảnh |
| Isolation Forest | Không nhãn | Đặc trưng giao dịch | Điểm bất thường | Phát hiện giao dịch lạ |
| K-Means (hoặc DBSCAN) + thành phần liên thông đồ thị (NetworkX) | Không nhãn | Đặc trưng tài khoản, đồ thị chuyển tiền | Cụm tài khoản đồng bọn | Gợi ý nhóm cho nhân viên |

**Điểm tổng** = trọng số kết hợp: P(Logistic), điểm Linear, nhãn CNN, điểm bất thường, tra cứu SĐT. Trọng số cấu hình trong `config.yaml`. Ngưỡng: Thấp dưới 35, Trung bình 35-65, Cao trên 65 (sẽ chỉnh theo kết quả đánh giá).

Quy tắc cứng (override): SĐT nằm trong danh sách đen thì ca tự động ở mức Cao.

**LLM** (Amazon Bedrock) dùng để: sinh giải thích và hội thoại, đọc ảnh làm phương án dự phòng khi OCR kém. LLM không quyết định điểm. Điểm do mô hình ML tính.

### 6.1 Dữ liệu
- **Giao dịch:** PaySim (Kaggle) làm nền. Chỉ giữ cột dùng chung của mọi ngân hàng: thời gian, số tiền, loại giao dịch, mã gửi, mã nhận, số dư trước/sau, nhãn gian lận. Bộ Credit Card Fraud (ULB) không dùng vì các cột đã qua PCA.
- **Cột bổ sung (tự sinh, bối cảnh Việt Nam):** tuổi tài khoản, đã kết bạn, trong danh bạ, lịch sử liên hệ, thiết bị, nội dung chuyển khoản tiếng Việt.
- **Văn bản lừa đảo tiếng Việt:** tự sinh bằng mẫu + biến thể, tham khảo kịch bản trên báo chí; bổ sung từ bộ dữ liệu spam/fraud công khai trên Kaggle/Hugging Face nếu giấy phép cho phép. Có tin nhắn bình thường (trả nợ bạn bè, tiền chợ, thanh toán đơn hàng) để giảm báo nhầm.
- **Ảnh chụp màn hình:** tự sinh bằng Pillow (giao diện chat giả lập, font tiếng Việt, nhiễu, xoay, nén), 4 lớp.
- Ghi rõ trong README và slide: dữ liệu mô phỏng nên số liệu đánh giá chỉ phản ánh dữ liệu mô phỏng.

### 6.2 Đánh giá
- Chia train/val/test theo thời gian hoặc theo tài khoản để tránh rò rỉ.
- Báo cáo: precision, recall, F1, PR-AUC cho phân loại; MAE cho Linear; accuracy và ma trận nhầm lẫn cho CNN.
- Thêm một tập kiểm tra "tin nhắn khác phân phối" (viết tay, khác mẫu sinh) để cho thấy giới hạn của mô hình.

## 7. Kiến trúc

```
Trình duyệt (React + Vite, giao diện mobile)
   |  HTTPS
Nginx / FastAPI (1 container, phục vụ cả frontend build)
   |-- Rule engine "người lạ"
   |-- Pipeline AI: OCR -> CNN -> Logistic -> Linear -> IsolationForest/Cluster -> điểm tổng
   |-- Chatbot (Bedrock; Ollama chỉ dùng khi phát triển cục bộ)
   |-- Adapter tra cứu SĐT (blacklist + mô phỏng nhà mạng)
   |-- SQLite
```

- Một EC2 chạy Docker. Python 3.11 hoặc 3.12 trong container (PyTorch chưa chắc hỗ trợ Python 3.14 trên máy bạn).
- Mô hình huấn luyện offline, lưu trong `models/`, nạp lúc khởi động.
- Bedrock gọi bằng `boto3`, dùng **IAM role gắn vào EC2** (`hackathon-bedrock-ec2`). Không dùng access key trong mã.

## 8. Mô hình dữ liệu (SQLite)

`users`(id, phone, name, role, created_at, device_id) ·
`contacts`(user_id, contact_phone) · `friends`(user_a, user_b) ·
`transactions`(id, sender_id, receiver_id, amount, note, created_at, is_first_time, stranger_score) ·
`messages`(id, from_id, to_id, text, created_at) ·
`cases`(id, user_id, txn_id, risk_score, risk_level, status, assigned_staff, shift, created_at) ·
`case_evidence`(case_id, type, content_or_path, ocr_text, cnn_label) ·
`case_actions`(case_id, staff_id, action, note, created_at) ·
`phone_blacklist`(phone, source, reason, added_at) ·
`staff_shifts`(staff_id, shift, date) ·
`chat_logs`(user_id, case_id, role, content, created_at)

## 9. API chính (FastAPI)

- `POST /auth/login`
- `GET /wallet/me`, `POST /wallet/transfer`
- `GET /transactions/incoming`
- `POST /assistant/chat` (văn bản + ảnh tùy chọn)
- `POST /cases` (người dùng gửi nhân viên)
- `GET /staff/cases?shift=`, `GET /staff/cases/{id}`
- `GET /staff/phone/{phone}`, `GET /staff/cases/{id}/graph`
- `POST /staff/cases/{id}/decision` (dangerous | low) và `POST /staff/cases/{id}/message`
- `GET /staff/cases/{id}/export`
- `POST /demo/simulate`, `POST /demo/reset`
- `GET /health`

## 10. Bảo mật và quyền riêng tư

- Phân quyền theo vai trò: người dùng chỉ thấy dữ liệu của mình, nhân viên chỉ thấy ca được gán hoặc trong ca trực.
- Mật khẩu băm (bcrypt), phiên bằng JWT, thời hạn ngắn.
- Ảnh người dùng gửi chỉ xử lý khi người dùng chủ động tải lên, có thông báo đồng ý trước khi gửi.
- Che số điện thoại một phần ở giao diện người dùng.
- Ảnh tải lên: giới hạn kích thước và định dạng, kiểm tra loại file.
- Không đưa khóa AWS hay key nào vào mã nguồn nộp. Dùng IAM role và biến môi trường.
- Chống prompt injection: nội dung tin nhắn và OCR là dữ liệu, không phải lệnh. Prompt hệ thống tách riêng, đầu ra LLM chỉ ảnh hưởng lời giải thích, không đổi điểm.
- Tài khoản dùng thử chỉ chứa dữ liệu giả.

## 11. Yêu cầu phi chức năng

- Phản hồi cảnh báo đầu tiên dưới 3 giây (rule + ML, không chờ LLM). Lời giải thích LLM có thể đến sau, hiển thị dạng stream.
- Giao diện tiếng Việt, hợp màn hình điện thoại.
- Tự khởi động lại khi EC2 reset (`docker compose` + `restart: unless-stopped`).
- Dự phòng khi Bedrock lỗi: chatbot trả lời bằng mẫu có sẵn dựa trên kết quả ML.

## 12. Tiêu chí nghiệm thu

1. Giám khảo đăng nhập bằng tài khoản dùng thử và chạy được kịch bản mô phỏng trong dưới 1 phút.
2. Giao dịch từ người lạ hiện cảnh báo, đúng với 5 điều kiện ở mục 5.2.
3. Chatbot đọc được ảnh mẫu và đưa ra mức rủi ro kèm lý do.
4. Ca xuất hiện trong hàng đợi nhân viên đúng ca trực.
5. Nhân viên bấm "Nguy hiểm" thì người dùng nhận tin nhắn trong app. Bấm "Thấp" thì người dùng thấy "Độ nguy hiểm thấp".
6. Tra cứu SĐT và đồ thị hoạt động trong màn chi tiết ca.
7. Có báo cáo đánh giá cho mỗi mô hình trong thư mục `reports/`.
8. Đủ 4 sản phẩm nộp, đúng giới hạn trang và thời lượng.

## 13. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Bedrock chưa bật model access hoặc sai region | Kiểm tra ngày 1 trong CloudShell (us-east-1 hoặc ap-southeast-1); dự phòng Ollama cục bộ cho dev và bản trả lời mẫu cho demo |
| Không gắn được role vào EC2 (tài khoản Sandbox hạn chế IAM) | Kiểm tra ngày 1 khi tạo EC2. Nếu không gắn được, hỏi ban tổ chức hoặc chạy backend trên Lambda dùng role `hackathon-bedrock-lambda` |
| Dữ liệu mô phỏng làm số liệu quá đẹp | Báo cáo trung thực, có tập khác phân phối |
| Thời gian ngắn (6 ngày) | Cắt phạm vi theo PLAN, đóng băng tính năng ngày 01/12 |
| EC2 nhỏ chạy CNN và OCR chậm | CNN nhỏ, suy luận CPU; ảnh thu nhỏ; OCR chạy bất đồng bộ |
| Hết credit hoặc EC2 bị dừng | Dùng instance vừa đủ, bật ghi chú chi phí, kiểm tra URL trước hạn nộp |

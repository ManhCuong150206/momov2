# Tasks: ScamShield

**Input**: `specs/001-scamshield/spec.md`, `plan.md`
**Định dạng**: `[ID] [P?] [Story] [Owner] Mô tả (đường dẫn)`

- **[P]**: làm song song được (khác file, không phụ thuộc).
- **[USn]**: user story trong spec. **A** = AI/dữ liệu/ML, **B** = backend ví, nhân viên, frontend, deploy.
- Ngày theo PLAN: N0 = 27/11, N1 = 28/11, N2 = 29/11, N3 = 30/11, N4 = 01/12 (đóng băng tối), N5 = 02/12, N6 = 03/12.

> **Đường dẫn trong danh sách là theo bố cục ban đầu.** Mã nguồn đã chuyển sang modular monolith (xem README, mục "Cấu trúc"). Ánh xạ:
> `backend/app/api/auth.py` → `modules/identity/api.py` · `api/wallet.py`, `services/stranger_rules.py` → `modules/wallet/` · `services/risk_engine.py`, `ocr.py`, `phone_lookup.py`, `graph.py`, `cnn_infer.py` → `modules/risk/` (CNN nằm trong `ml_models.py`) · `api/cases.py`, `api/staff.py`, `services/shift_assign.py`, `services/audit.py` → `modules/cases/` · `api/assistant.py`, `services/llm_client.py` → `modules/assistant/` · `db/seed.py` → `modules/demo/seed.py` · `models/`, `db/` → `models.py` trong từng module và `shared/db.py` · `frontend/src/pages/*.tsx` → `frontend/src/modules/*/*.jsx`.
> Nhật ký các việc làm sau ngày 28/11 nằm ở [`docs/nhat-ky-thuc-hien.md`](../../docs/nhat-ky-thuc-hien.md).

## Phase 0: Kiểm tra khả thi (N0, chặn mọi việc khác)

- [ ] T001 [A] Trong CloudShell `ap-southeast-1`, chạy `aws bedrock list-foundation-models` và `aws bedrock-runtime converse` thử model hỗ trợ tiếng Việt và ảnh. Ghi model ID vào `config.yaml`.
- [ ] T002 [B] Tạo EC2 (t3.large hoặc t3.xlarge, 30 GB, Ubuntu), gắn instance profile `hackathon-bedrock-ec2`, mở cổng 80/443, cổng 22 chỉ cho IP của nhóm.
- [ ] T003 [B] Từ EC2 gọi Bedrock bằng `boto3` để xác nhận role hoạt động. Nếu lỗi, email ban tổ chức ngay và chuyển sang phương án Lambda hoặc Ollama (chỉ dev).
- [x] T004 [P] [A] Khởi tạo repo, cấu trúc thư mục theo plan, `.gitignore` (loại `.env`, `*.pem`, dữ liệu thô lớn), `.env.example`, `config.yaml` mẫu.
- [ ] T005 [P] [A] Thu hồi khóa RSA đã gửi trong chat (việc của chủ tài khoản).
- [x] T006 [A+B] Thống nhất chữ ký `risk_engine.score(case_input) -> RiskResult` và schema JSON của `RiskResult` (điểm, mức, yếu tố đóng góp) trong `backend/app/services/risk_engine.py` (stub).

**Checkpoint**: có model ID chạy được, EC2 chạy được, quyết định cuối về LLM.

## Phase 1: Nền tảng (N1)

**Owner B: ví và khung ứng dụng**

- [x] T010 [B] Khung FastAPI, `config.py` đọc `config.yaml` và biến môi trường, `GET /health` (`backend/app/`).
- [x] T011 [B] Mô hình SQLAlchemy và schema SQLite theo plan, gồm `users.flagged`, `cases.decision`, `cases.explanation_json`, `transactions.anomaly_score` (`backend/app/models/`, `backend/app/db/`).
- [x] T012 [B] Đăng nhập JWT hạn ngắn, bcrypt, phân quyền theo vai trò, `POST /auth/login` (`backend/app/api/auth.py`).
- [x] T013 [B] Seed 3 tài khoản dùng thử và dữ liệu giả (`backend/app/db/seed.py`).
- [x] T014 [B] [US6] API ví: `GET /wallet/me`, `POST /wallet/transfer` (từ chối khi thiếu số dư hoặc tài khoản bị gắn cờ), lịch sử, bạn bè, danh bạ (`backend/app/api/wallet.py`).
- [x] T015 [B] [US1] Rule engine "người lạ" 5 điều kiện, ngưỡng cấu hình được (`backend/app/services/stranger_rules.py`).
- [x] T016 [B] [US1] Test đơn vị rule engine: đủ 5 điều kiện, ngưỡng 2/3, bạn bè trong danh bạ (`backend/tests/test_stranger_rules.py`).
- [x] T017 [P] [B] Khung React + Vite, định tuyến, màn đăng nhập, màn ví giao diện mobile tiếng Việt (`frontend/src/`).

**Owner A: dữ liệu và mô hình văn bản**

- [x] T020 [A] Tải PaySim, giữ cột chung, ghi nguồn và giấy phép vào README (`ml/data_gen/`).
- [x] T021 [A] Bộ sinh dữ liệu Việt Nam: người dùng, danh bạ, bạn bè, tuổi tài khoản, liên hệ, thiết bị, nội dung chuyển khoản (`ml/data_gen/gen_accounts.py`).
- [x] T022 [A] Bộ sinh tin nhắn lừa đảo và bình thường (mẫu + biến thể, gán nhãn) (`ml/data_gen/gen_text.py`).
- [x] T023 [A] [US2] Huấn luyện Logistic Regression (TF-IDF ký tự + từ, đặc trưng giao dịch), chia theo tài khoản, xuất `ml/models/logreg.joblib` và `ml/reports/logreg.md` (`ml/train/train_logreg.py`).

**Checkpoint**: đăng nhập, chuyển tiền, cảnh báo người lạ qua API hoạt động. Có mô hình Logistic đầu tiên.

## Phase 2: AI cốt lõi và ca (N2)

**Owner A**

- [x] T030 [A] [US2] Linear Regression cho điểm rủi ro 0-100, báo cáo MAE (`ml/train/train_linreg.py`, `ml/reports/linreg.md`).
- [x] T031 [P] [A] [US4] Isolation Forest cho điểm bất thường (`ml/train/train_iforest.py`).
- [x] T032 [P] [A] [US4] K-Means + đồ thị NetworkX tìm nhóm đồng bọn (`ml/train/train_cluster.py`, `backend/app/services/graph.py`).
- [x] T033 [A] [US2] Sinh ảnh chụp màn hình bằng Pillow, 4 lớp, có nhiễu, xoay, nén, font tiếng Việt (`ml/data_gen/gen_screenshots.py`).
- [x] T034 [A] [US2] Huấn luyện CNN nhỏ (PyTorch, CPU), xuất `ml/models/cnn.pt`, `ml/reports/cnn.md` gồm accuracy và ma trận nhầm lẫn (`ml/train/train_cnn.py`).

**Owner B**

- [x] T035 [B] [US2] Màn cảnh báo người lạ và giao diện chatbot: nhập văn bản, tải ảnh, hộp xin đồng ý trước khi gửi ảnh (`frontend/src/pages/Chat.tsx`).
- [x] T036 [B] [US3] Hệ thống ca: `POST /cases`, lưu bằng chứng, giới hạn kích thước và định dạng ảnh, kiểm tra loại file (`backend/app/api/cases.py`).
- [x] T037 [B] [US3] Gán ca theo ca trực, nhân viên ít ca nhất, múi giờ `Asia/Ho_Chi_Minh` (`backend/app/services/shift_assign.py`).
- [x] T038 [B] [US3] Test đơn vị gán ca: mỗi khung giờ, cân bằng tải, không có nhân viên trực (`backend/tests/test_shift_assign.py`).

**Checkpoint**: mọi mô hình bắt buộc (Logistic, Linear, CNN) có file mô hình và báo cáo. Ca tạo được và gán đúng ca trực.

## Phase 3: Ghép pipeline (N3)

**Owner A**

- [x] T040 [A] [US2] Module OCR Tesseract `vie`, trả chữ và độ tin cậy, thử với ảnh sinh ra và vài ảnh viết tay (`backend/app/services/ocr.py`).
- [x] T041 [A] [US2] Suy luận CNN trên CPU, ảnh thu nhỏ (`backend/app/services/cnn_infer.py`).
- [x] T042 [A] [US2] `risk_engine`: gộp các mô hình thành điểm tổng, yếu tố đóng góp, override SĐT danh sách đen, trọng số và ngưỡng từ `config.yaml` (`backend/app/services/risk_engine.py`).
- [x] T043 [A] [US2] Test `risk_engine`: override blacklist, ngưỡng Thấp/Trung bình/Cao, thay đổi nội dung tin nhắn kiểu injection không đổi điểm (`backend/tests/test_risk_engine.py`).
- [x] T044 [A] [US2] `llm_client`: Bedrock `converse_stream`, prompt hệ thống, guardrail (không khẳng định chắc chắn, không bảo tự chuyển tiền), dữ liệu người dùng đặt trong khối phân tách, bản trả lời mẫu khi lỗi, Ollama cho dev (`backend/app/services/llm_client.py`).
- [x] T045 [A] [US2] `POST /assistant/chat` và `POST /assistant/consent`: gửi sự kiện `risk` ngay, sau đó `token` stream. Ghi `chat_logs`. Từ chối ảnh khi chưa đồng ý (`backend/app/api/assistant.py`).
- [x] T046 [A] [US2] Tự động tạo ca khi mức Cao.

**Owner B**

- [x] T047 [B] [US4] Cổng nhân viên: `GET /staff/cases?shift=`, `GET /staff/cases/{id}`, sắp theo rủi ro và thời gian chờ, kiểm tra quyền (`backend/app/api/staff.py`).
- [x] T048 [B] [US4] Tra cứu SĐT: danh sách đen + adapter giả lập nhà mạng, `GET /staff/phone/{phone}` (`backend/app/services/phone_lookup.py`).
- [x] T049 [B] [US4] `GET /staff/cases/{id}/graph` trả dữ liệu từ NetworkX, hiển thị bằng thư viện đồ thị (`frontend/src/pages/CaseDetail.tsx`).
- [x] T050 [B] [US4] Frontend: danh sách ca, lọc ca trực và trạng thái, màn chi tiết (tóm tắt, điểm, bằng chứng, OCR, tra SĐT, đồ thị, nhóm đồng bọn).

**Checkpoint**: chatbot chạy đầu cuối, ca hiện trong màn nhân viên với đủ thông tin.

## Phase 4: Hoàn thiện luồng và deploy (N4, đóng băng tối)

**Owner A**

- [x] T060 [A] Tập kiểm tra tin nhắn khác phân phối (viết tay), bổ sung vào các báo cáo (`ml/eval/ood_set.csv`; đánh giá nằm trong `ml/train/train_logreg.py`).
- [ ] T061 [A] Chỉnh ngưỡng và trọng số theo kết quả đánh giá. Xuất `ml/reports/summary.md` cho slide.
- [x] T062 [A] [US2] Hiển thị giải thích mô hình (hệ số Logistic, yếu tố đóng góp) trong UI chatbot và màn ca.

**Owner B**

- [x] T063 [B] [US4] `POST /staff/cases/{id}/decision` (dangerous | low), `POST /staff/cases/{id}/message`, đặt cờ `flagged` khi Nguy hiểm, `GET /staff/cases/{id}/export` CSV/JSON (`backend/app/api/staff.py`).
- [x] T064 [B] [US4] Nhật ký hành động nhân viên (`backend/app/services/audit.py`, bảng `case_actions`).
- [x] T065 [B] [US3] Thông báo thời gian thực: `GET /events/stream` (SSE) và `GET /events/poll?since=` dự phòng, frontend hiển thị tin nhân viên và "Độ nguy hiểm thấp".
- [x] T066 [B] [US5] `POST /demo/simulate` và `POST /demo/reset`, hai nút trên UI.
- [ ] T067 [B] Dockerfile (Python 3.11, Tesseract `vie`, PyTorch CPU), `docker-compose.yml` với `restart: unless-stopped` và volume SQLite, deploy lên EC2. _(Build image thành công 28/11 (2,26 GB), chạy container đạt kiểm thử khói `backend/tests/smoke_container.py`: OCR `vie`, CNN, RAG, luồng nhân viên. Còn deploy EC2.)_
- [ ] T068 [B] Kiểm tra URL công khai từ mạng khác (4G).
- [ ] T069 [A+B] **Tối: đóng băng tính năng.**

## Phase 5: Kiểm thử, tài liệu, video (N5, chỉ sửa lỗi)

- [ ] T070 [A+B] Kiểm thử đầu cuối theo 8 tiêu chí SC-001 đến SC-008. Sửa lỗi. _(28/11 trên container cục bộ: SC-001..SC-007 đạt, xem `docs/ket-qua-kiem-thu.md`. Chạy lại `backend/tests/check_success_criteria.py <URL>` sau deploy; SC-001 cần 1 người thử thật.)_
- [x] T071 [P] [A+B] Kiểm tra bảo mật: người dùng không đọc được ca người khác, nhân viên không đọc ca ngoài ca trực, giới hạn upload, che SĐT, không có key trong repo (`git grep` tìm `AKIA`, `BEGIN RSA`). _(`backend/tests/test_security.py`. Repo chưa là git nên đã quét bằng `Select-String`: không có khóa.)_
- [x] T072 [P] [A] README: cách chạy, công nghệ, danh sách tài sản, thư viện mở, công cụ AI (Kiro, Bedrock, PaySim, nguồn dữ liệu khác), lưu ý dữ liệu mô phỏng, đường dẫn `ml/reports/`.
- [ ] T073 [P] [A+B] Video MP4 tối đa 3 phút theo kịch bản trong PLAN (`docs/demo.mp4`). _(Kịch bản: `docs/kich-ban-video.md`.)_
- [ ] T074 [P] [A+B] Slide PDF tối đa 10 trang theo PLAN (`docs/slide.pdf`). _(Bản nháp 10 trang từ `docs/slide.html`. Cần nhóm duyệt nội dung và điền URL.)_
- [ ] T075 [P] [B] PDF hướng dẫn 1 trang A4: link, tài khoản dùng thử, 4 bước thử nhanh (`docs/huong-dan.pdf`). _(Đã xuất 1 trang. Còn điền URL: `scripts/build_pdfs.ps1 -Url <URL>`.)_

## Phase 6: Nộp bài (N6)

- [ ] T080 [A+B] Sáng: kiểm tra URL, tài khoản dùng thử, dung lượng đĩa EC2 và credit.
- [ ] T081 [A+B] Đóng gói `.zip` mã nguồn không chứa `.env`, `.pem`, dữ liệu thô lớn. _(Script `scripts/make_zip.py` có quét khóa. Chạy lại ngay trước khi nộp.)_
- [ ] T082 [A+B] Nộp 4 thành phần trước giờ cuối. Giữ bản dự phòng.

## Phụ thuộc

- Phase 0 chặn Phase 3 (LLM) và T067 (deploy). T004 và T006 chặn mọi phase sau.
- T011 chặn T012 đến T015 và T036. T015 chặn T045.
- T023, T030, T031, T034 chặn T042. T040 và T041 chặn T042. T042 chặn T045 và T046.
- T036 và T037 chặn T047. T048 chặn T042 (đầu vào tra SĐT). T032 chặn T049.
- T063 chặn T065. T067 cần mọi model trong `ml/models/` và T045.
- Phase 4 phải xong trước tối 01/12. Phase 5 và 6 không thêm tính năng.

## Cắt giảm khi chậm (theo thứ tự, từ PLAN)

1. T049: đồ thị tương tác thành ảnh tĩnh hoặc bảng quan hệ.
2. T065: bỏ SSE, dùng polling 3 giây.
3. T032: giữ K-Means, bỏ DBSCAN.
4. T037: gán ca theo vòng tròn.
5. Giữ nguyên: luồng người dùng, luồng nhân viên, Logistic, Linear, CNN, triển khai online.

## Chiến lược triển khai

1. Làm hết Phase 0, rồi chạy song song A và B trong Phase 1 và 2.
2. Cuối N2 có một lát cắt tối thiểu: giao dịch đến, cảnh báo, ca được tạo (risk_engine còn stub).
3. N3 thay stub bằng pipeline thật, kiểm tra từng bước theo checkpoint.
4. Sau mỗi checkpoint, chạy kịch bản mô phỏng để chắc chắn luồng chính chưa hỏng.

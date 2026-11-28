# Implementation Plan: ScamShield

**Branch**: `001-scamshield` | **Date**: 2025-11-27 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification từ `specs/001-scamshield/spec.md`

## Summary

Ví mô phỏng có cảnh báo "người lạ" bằng rule engine, chatbot AI chấm rủi ro bằng pipeline ML (Logistic, Linear, CNN, Isolation Forest, K-Means + NetworkX) cộng tra cứu SĐT, và cổng nhân viên xử lý ca. LLM (Amazon Bedrock, `ap-southeast-1`) chỉ sinh lời giải thích, không đổi điểm. Một container FastAPI phục vụ cả API và frontend React build, chạy trên một EC2 bằng `docker compose`.

## Technical Context

**Language/Version**: Python 3.11 (container), TypeScript + React 18 (Vite)
**Primary Dependencies**: FastAPI, SQLAlchemy, Pydantic, python-jose (JWT), passlib/bcrypt, scikit-learn, PyTorch (CPU), NetworkX, pytesseract + Tesseract `vie`, Pillow, boto3, pandas. Frontend: React Router, thư viện đồ thị (Cytoscape.js hoặc react-force-graph).
**Storage**: SQLite (một file, mount volume Docker). Tệp ảnh trên đĩa, đường dẫn lưu trong `case_evidence`.
**Testing**: pytest (rule engine, risk engine, phân quyền, API), kiểm thử đầu cuối thủ công theo spec mục tiêu chí thành công.
**Target Platform**: Ubuntu trên EC2 (t3.large hoặc t3.xlarge, 30 GB), Docker, Nginx hoặc Caddy lo HTTPS.
**Project Type**: Web application (backend + frontend)
**Performance Goals**: Cảnh báo đầu tiên dưới 3 giây (rule + ML, không chờ LLM). Suy luận CNN và OCR chạy bất đồng bộ trên CPU.
**Constraints**: Không khóa AWS trong mã (IAM role). Mô hình nạp lúc khởi động. Hạn nộp 03/12, đóng băng tính năng tối 01/12.
**Scale/Scope**: Demo, dưới 10 người dùng đồng thời. 3 tài khoản dùng thử. 7 màn hình chính.

## Constitution Check

Repo chưa có `constitution.md`, nên không có cổng kiểm tra. Nguyên tắc tự áp dụng, lấy từ spec: không khóa trong mã, LLM không đổi điểm, dữ liệu demo toàn dữ liệu giả, báo cáo trung thực về dữ liệu mô phỏng.

## Quyết định kỹ thuật (Phase 0)

| Chủ đề | Quyết định | Lý do | Phương án đã loại |
|---|---|---|---|
| Web framework | FastAPI | Nhanh, có Pydantic, hỗ trợ SSE/stream | Flask (thiếu async/stream gọn) |
| Thời gian thực | SSE, dự phòng polling 3 giây | Một chiều server tới client là đủ, đơn giản hơn WebSocket | WebSocket |
| LLM | Bedrock `converse`/`converse_stream` qua boto3, model ID đặt trong `config.yaml`, region `ap-southeast-1` | Role IAM, không khóa. Model chưa chốt nên để cấu hình | Ollama (chỉ dev) |
| Mô hình văn bản | Logistic Regression + TF-IDF ký tự và từ | Yêu cầu của spec, giải thích được bằng hệ số | Transformer (nặng, không cần) |
| Điểm liên tục | Linear Regression | Yêu cầu của spec | |
| CNN | CNN nhỏ PyTorch, ảnh 128x128 xám, 4 lớp | Chạy được trên CPU | Mô hình tiền huấn luyện lớn |
| Bất thường | Isolation Forest | Không nhãn, nhanh | |
| Nhóm đồng bọn | K-Means + thành phần liên thông NetworkX | DBSCAN cắt đầu tiên nếu trễ | |
| OCR | Tesseract `vie` trong container, LLM đọc ảnh khi độ tin cậy OCR thấp | Spec yêu cầu | |
| Gán ca trực | Tính theo giờ máy chủ (múi giờ `Asia/Ho_Chi_Minh`), nhân viên ít ca nhất | Spec FR-016. Cắt xuống vòng tròn nếu chậm | |
| Frontend phục vụ | FastAPI `StaticFiles` phục vụ bản build | Một container, bớt cấu hình | Nginx riêng |
| HTTPS | Caddy hoặc Nginx + Let's Encrypt nếu có tên miền, nếu không dùng HTTP trên IP | Đề chỉ cần URL công khai | |
| Chặn tài khoản gắn cờ | Cột `flagged` trên `users`, `POST /wallet/transfer` từ chối khi cờ bật | FR-035 | |

**Công thức điểm tổng** (trọng số trong `config.yaml`, khởi tạo để chỉnh sau đánh giá):
`score = 100 * (w1*P_logreg + w2*linear/100 + w3*cnn_risk + w4*anomaly + w5*phone_lookup)`.
Override: SĐT trong danh sách đen thì mức Cao. `risk_engine` trả về điểm, mức và danh sách yếu tố đóng góp (từng thành phần nhân trọng số, kèm hệ số Logistic hàng đầu).

**Chống prompt injection**: tin nhắn và chữ OCR được đưa vào prompt trong khối dữ liệu có thẻ phân tách. Prompt hệ thống tách riêng. Điểm tính xong trước khi gọi LLM, nên đầu ra LLM không tác động được tới điểm.

**Dữ liệu và huấn luyện** (offline, trong `ml/`): PaySim giữ cột chung, sinh thêm cột Việt Nam, sinh văn bản (mẫu + biến thể, có tin bình thường), sinh ảnh bằng Pillow. Chia train/val/test theo tài khoản. Có tập tin nhắn viết tay khác phân phối. Báo cáo ghi vào `reports/`.

## Data Model (Phase 1)

Theo SPEC mục 8, thêm:
- `users.flagged` (bool, mặc định 0), `users.flagged_at`.
- `cases.explanation_json` (yếu tố đóng góp), `cases.decision` (dangerous | low | null).
- `transactions.anomaly_score`.

Quan hệ chính: `cases` -> `users`, `transactions`; `case_evidence` và `case_actions` -> `cases`; `staff_shifts` -> `users` (nhân viên).

## API Contracts (Phase 1)

Theo SPEC mục 9, thêm:
- `GET /events/stream` (SSE, người dùng nhận tin nhắn nhân viên và kết luận), kèm `GET /events/poll?since=` làm dự phòng.
- `POST /assistant/chat` trả stream (SSE): sự kiện `risk` (điểm, mức, yếu tố) ngay lập tức, sau đó các sự kiện `token` của lời giải thích.
- `POST /assistant/consent` ghi nhận đồng ý gửi ảnh, và `POST /assistant/chat` từ chối ảnh khi chưa có đồng ý.

Mọi endpoint `/staff/*` kiểm tra vai trò và việc ca thuộc nhân viên hoặc ca trực của họ.

## Project Structure

### Documentation (feature này)

```
specs/001-scamshield/
  spec.md
  plan.md
  tasks.md     # bước /speckit.tasks
```

### Source Code (repository root)

```
backend/
  app/
    api/         # auth, wallet, assistant, cases, staff, demo, events
    services/    # stranger_rules, risk_engine, ocr, cnn_infer, llm_client,
                 # phone_lookup, graph, shift_assign, audit
    models/      # SQLAlchemy models
    db/          # session, seed, demo reset
    config.py    # đọc config.yaml và biến môi trường
  tests/
ml/
  data_gen/      # users, transfers, text, screenshots
  train/         # logreg, linreg, iforest_cluster, cnn
  eval/          # đánh giá, tập khác phân phối
  models/        # *.joblib, cnn.pt
  reports/       # logreg.md, linreg.md, cnn.md, anomaly.md, summary.md
frontend/
  src/           # pages: Login, Wallet, Chat, Staff queue, Case detail
docs/            # huong-dan.pdf, slide.pdf, demo.mp4
config.yaml  Dockerfile  docker-compose.yml  .env.example  README.md
```

> **Cập nhật 28/11:** backend chuyển sang modular monolith (`backend/app/shared` + `backend/app/modules/{identity,notifications,wallet,risk,cases,assistant,demo}`), frontend chia `src/shared` + `src/modules`. Sơ đồ ở trên là bản ban đầu; cấu trúc hiện hành và quy tắc phụ thuộc xem README mục "Cấu trúc".

**Structure Decision**: Web application với `backend/` và `frontend/`. Thư mục `ml/` tách riêng để huấn luyện offline, chỉ copy `ml/models/` vào image. SPEC mục 12 yêu cầu `reports/`, nên báo cáo nằm ở `ml/reports/` và README trỏ tới.

## Phân công và mốc

Theo PLAN.md. Người A: `ml/`, `risk_engine`, `ocr`, `cnn_infer`, `llm_client`, `/assistant/chat`. Người B: ví, rule engine, cases, cổng nhân viên, SSE, frontend, Docker, deploy. Ranh giới ghép: `risk_engine.score(case_input) -> RiskResult` do A cung cấp, B gọi. Hai người thống nhất chữ ký hàm này trong ngày 1.

Thứ tự cắt giảm khi chậm giữ theo PLAN.md.

## Rủi ro mở

- Model ID Bedrock chưa biết: `llm_client` đọc từ cấu hình và có bản trả lời mẫu, nên không chặn phát triển.
- Role EC2 chưa chắc gắn được: nếu không, phương án Lambda cần đổi cách deploy phần gọi LLM. Quyết định ngay sau khi kiểm tra ngày 0.
- Tesseract và PyTorch làm image lớn. Dùng bản PyTorch CPU và kiểm tra dung lượng đĩa 30 GB.
- Số liệu mô hình trên dữ liệu mô phỏng sẽ rất cao. Báo cáo kèm tập khác phân phối và ghi rõ giới hạn.

## Complexity Tracking

Không có vi phạm cần biện minh.

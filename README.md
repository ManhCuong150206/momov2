# ScamShield

Trợ lý chống lừa đảo "chuyển nhầm tiền" cho ví điện tử (sản phẩm dự thi MoMo Tech Contest). Ví mô phỏng cảnh báo khi nhận tiền từ người lạ, chatbot AI chấm mức rủi ro từ giao dịch, tin nhắn và ảnh chụp màn hình, nhân viên xác minh ca và phản hồi trong app.

**Mọi dữ liệu là dữ liệu giả và mô phỏng.** Số liệu đánh giá chỉ phản ánh dữ liệu mô phỏng. Không có tích hợp thật với MoMo, nhà mạng hay ngân hàng.

## Dùng thử nhanh

- URL: `<điền URL công khai sau khi deploy>`
- Tài khoản (mật khẩu chung `Demo@1234`): `user_demo`, `staff_demo_1`, `staff_demo_2`
- Các bước: đăng nhập `user_demo` → **Mô phỏng kịch bản lừa đảo** → thử dán tin nhắn hoặc đính kèm ảnh mẫu để phân tích → **Kiểm tra người nhận tiền trả lại** → nhập ví được yêu cầu `0987000222` và số tiền `3.000.000` → **Kiểm tra giao dịch**. Cảnh báo hiển thị người gửi và người định nhận. Chọn **Gửi cho nhân viên kiểm tra** để lưu đối chiếu vào ca. Đăng nhập `staff_demo_1` ở tab khác, mở ca, kết luận rồi quay lại ví xem thông báo.
- **Đối chiếu biên lai:** tại **Tổng quan**, lấy mã `#...` của một khoản tiền đến trong lịch sử và nhập số tiền cần đối chiếu. Ví báo có bản ghi khớp, lệch số tiền hoặc chưa thấy khoản đến mang mã đó. Kết quả chỉ xác nhận dữ liệu trong sổ ví mô phỏng. Ý tưởng dựa trên khuyến cáo [đối chiếu sao kê tài khoản thụ hưởng của MoMo](https://www.momo.vn/hoi-dap/vi-sao-tai-khoan-da-bi-tru-tien-nhung-tai-khoan-ngan-hang-nguoi-nhan-chua-nhan-duoc) và [cảnh báo về biên lai giả của Bộ Công an](https://www.bocongan.gov.vn/bai-viet/nang-cao-canh-giac-truoc-25-kich-ban-lua-dao-tren-khong-gian-mang-nam-2026-1788865614).
- **Tiến độ hồ sơ:** trong **Trợ lý AI → Nhân viên hỗ trợ**, người dùng xem lúc hồ sơ được tiếp nhận, lúc nhân viên bắt đầu kiểm tra và lúc có kết luận. Các mốc tự cập nhật khi nhận sự kiện.

## Cấu trúc (modular monolith)

Một ứng dụng triển khai (một container), chia thành các module nghiệp vụ có ranh giới rõ. Mỗi module tự giữ bảng, API và logic của mình; module khác chỉ dùng **API công khai** khai báo trong `__init__.py` của nó. Phụ thuộc một chiều, giao tiếp ngược chiều bằng domain event. `backend/tests/test_architecture.py` kiểm tra tự động các quy tắc này.

```
backend/app/
  main.py                  điểm lắp ráp: nạp module theo thứ tự, gắn router, middleware, phục vụ frontend
  shared/                  lõi dùng chung, KHÔNG import module: config, db (Base, phiên), security, clock,
                           events (domain event trong tiến trình), rate_limit
  modules/
    __init__.py            DEPENDENCIES + ORDER: ai được dùng ai
    identity/              tài khoản, đăng nhập (khóa sau 5 lần sai), quên mật khẩu, phân quyền     -> (không)
    notifications/         thông báo, tin nhắn, hub SSE đẩy sự kiện                                 -> identity
    wallet/                ví, chuyển tiền, rule "người lạ" 5 điều kiện                             -> identity, notifications
    risk/                  mô hình ML, OCR, tra cứu SĐT, đồ thị, điểm rủi ro                       -> identity, wallet
    cases/                 ca, phân ca trực, cổng nhân viên, nhật ký                               -> identity, notifications, wallet, risk
    assistant/             chatbot, LLM + bộ lọc, ngân sách LLM, RAG, gửi ca cho nhân viên          -> identity, wallet, risk, cases
    demo/                  dữ liệu giả, mô phỏng, đặt lại                                          -> mọi module
  Mỗi module: __init__.py (API công khai), models.py (bảng), api.py (router), service.py / các file nghiệp vụ.
backend/tests/             pytest (gồm test kiến trúc) + script kiểm thử trên container
backend/scripts/           check_bedrock.py

frontend/src/
  main.jsx, App.jsx        khởi động, chọn màn hình theo vai trò
  shared/                  api.js, live.js (một kết nối SSE/tab), useLive.js, Layout, ThemeToggle, styles.css, assets/
  modules/                 auth/ (đăng nhập, quên mật khẩu)  wallet/ (ví)  assistant/ (trợ lý AI)
                           cases/ (cổng nhân viên)  notifications/ (thông báo)  -- trùng tên module backend

ml/        pipeline huấn luyện offline, tách khỏi ứng dụng: data_gen/ train/ eval/ models/ reports/ knowledge/
deploy/    ec2_setup.sh, docker-compose.https.yml + Caddyfile (HTTPS)
scripts/   make_zip.py (đóng gói nộp bài), build_pdfs.ps1 (xuất PDF)
docs/      samples/ (ảnh mẫu)  img/  huong-dan.html/.pdf  slide.html/.pdf  kich-ban-video.md  ket-qua-kiem-thu.md
specs/     spec.md, plan.md, tasks.md
config.yaml  Dockerfile  docker-compose.yml  .env.example
```

Domain event hiện có: `wallet.transaction_created` (risk chấm điểm bất thường) và `identity.user_logged_in` (cases gán ca đang chờ khi nhân viên đăng nhập).

**Không gọi API định kỳ.** Mỗi tab giữ một kết nối SSE (`/events/stream`); server chỉ gửi khi có thao tác (`txn_incoming`, `wallet_changed`, `case_changed`, `queue_changed`, `notification`, `reset`) và 15 giây một dòng ping. Trang chỉ tải dữ liệu khi mở, khi người dùng thao tác hoặc khi nhận sự kiện. Tab ẩn thì đóng kết nối; quay lại thì tải lại một lần. SSE bị chặn thì hỏi thưa 15 giây/lần, chỉ khi tab đang hiện. Đo bằng `python backend/tests/measure_idle_traffic.py`: 0 request trong 45 giây để yên với một tab người dùng và một tab nhân viên. Hub sự kiện nằm trong bộ nhớ, đúng với một tiến trình uvicorn; chạy nhiều tiến trình thì cần Redis pub/sub.

## Chạy cục bộ

Cần Python 3.11 hoặc 3.12 (PyTorch chưa chắc hỗ trợ 3.14) và Node 20+. Tesseract (gói tiếng Việt) là tùy chọn: thiếu thì OCR trả rỗng và hệ thống vẫn chạy.

Lần đầu, chạy các lệnh sau từ thư mục gốc dự án trên Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
npm.cmd --prefix frontend ci
```

Mở hai cửa sổ PowerShell tại thư mục gốc dự án.

```powershell
# Cửa sổ 1, backend cổng 8000
npm.cmd run dev:be
```

```powershell
# Cửa sổ 2, frontend cổng 5173
npm.cmd run dev:fe
```

Mở http://localhost:5173. Lệnh backend dùng Python trong `.venv` và tự nạp lại khi mã thay đổi. Trên Linux hoặc macOS, chạy `python -m uvicorn app.main:app --reload` trong `backend/` sau khi kích hoạt môi trường Python.

Nút mặt trăng/mặt trời ở góc trên đổi giao diện sáng/tối. Lần đầu ứng dụng theo chế độ hệ thống. Sau khi bạn đổi, lựa chọn được lưu trong trình duyệt.

Để FastAPI phục vụ giao diện đã đóng gói, chạy `npm.cmd run build` trong `frontend/`, khởi động lại backend và mở http://localhost:8000.

Kiểm thử: `cd backend ; python -m pytest -q` và `python -m pytest ml/knowledge/test_knowledge.py -q` từ thư mục gốc. Kiểm thử khói trên container đang chạy: `python backend/tests/smoke_container.py http://localhost:8080`. Đối chiếu tiêu chí thành công: `python backend/tests/check_success_criteria.py http://localhost:8080`. Hai script tạo dữ liệu thử nên dùng trên bản riêng có dữ liệu mới.

Unit test frontend từ thư mục gốc: `node --test frontend/tests/wallet-amount.test.js`. Bài E2E chạy trên trình duyệt thật và cần một bản mới dùng dữ liệu riêng. Có thể mở bản thử bằng `docker build -t scamshield-e2e .` rồi chạy `docker run --rm -p 127.0.0.1:8769:8000 -e LLM_PROVIDER=template scamshield-e2e`. Sau khi `http://localhost:8769/health` trả 200, chạy trong PowerShell từ thư mục gốc:

```powershell
npx.cmd --yes --package @playwright/cli playwright-cli -s=scamshield-e2e open http://localhost:8769 --browser=msedge
npx.cmd --yes --package @playwright/cli playwright-cli -s=scamshield-e2e run-code --filename frontend/tests/wallet-case.e2e.js
npx.cmd --yes --package @playwright/cli playwright-cli -s=scamshield-e2e close
```

Bài E2E tạo giao dịch và hồ sơ. Khi chạy lại, khởi động một container mới để có dữ liệu ban đầu.

Bản demo mặc định tắt đặt lại dữ liệu toàn cục. Nếu đang dùng một bản thử riêng có thể xóa toàn bộ dữ liệu, đặt `DEMO_ENABLE_RESET=1` trong môi trường backend rồi khởi động lại. Ở PowerShell, chạy `$env:DEMO_ENABLE_RESET = "1"` trước `npm.cmd run dev:be`. Khi dùng Compose, đặt biến trong `.env` và tạo lại container. Giữ giá trị `0` trên bản công khai.

Phần [đối chiếu tính năng với MoMo, ScamShield Singapore và Stripe](docs/doi-chieu-san-pham.md) có kịch bản thử hoàn tiền nhiều lần và hai hướng phát triển tiếp theo.

### Xem thử Glassy Dashboard

Chạy `npm.cmd run dev:fe` rồi mở [Glassy Dashboard](http://localhost:5173/glassy-dashboard). Mẫu chạy bằng dữ liệu minh họa trong trình duyệt. Ví, Trợ lý AI và cổng nhân viên của ScamShield vẫn mở từ trang chủ.

Component dùng lại nằm ở `frontend/src/components/ui/glassy-dashboard.tsx`. Thư mục `components/ui` tập trung component giao diện dùng chung và hỗ trợ import bằng `@/components/ui/glassy-dashboard`. Các màn hình nghiệp vụ nằm trong `frontend/src/modules`. CSS dùng chung nằm ở `frontend/src/shared/styles.css`, còn CSS của mẫu dùng các lớp riêng có tiền tố `gd-`. Vite đọc TSX trực tiếp, GSAP chạy hiệu ứng và Lucide cung cấp biểu tượng. Ảnh nền đi kèm mẫu được lưu cục bộ, với ghi công trong trang xem thử.

Nếu muốn thiết lập đầy đủ TypeScript, Tailwind và shadcn/ui cho các component sau này, thực hiện trong thư mục `frontend`:

1. Chạy `npm install -D typescript @types/node @types/react@18 @types/react-dom@18`. Tạo `tsconfig.json` để bật `allowJs`, `jsx: "react-jsx"` và ánh xạ `"@/*": ["./src/*"]` trong `compilerOptions.paths`. Giữ alias tương ứng trong Vite.
2. Chạy `npm install -D tailwindcss @tailwindcss/vite`. Đăng ký `tailwindcss()` cùng plugin React trong Vite và import Tailwind từ stylesheet chính. Kiểm tra lại giao diện vì Tailwind Preflight có thể thay đổi mặc định của CSS toàn trang. [Hướng dẫn Tailwind cho Vite](https://tailwindcss.com/docs/installation/using-vite)
3. Chạy `npx shadcn@latest init`. Kiểm tra `components.json` trỏ đến stylesheet chính và alias `ui` là `@/components/ui` trước khi thêm component. [Hướng dẫn shadcn/ui cho Vite](https://ui.shadcn.com/docs/installation/vite)

### Mô phỏng Thanh khoản Nhuộm Mực Số

Đăng nhập `user_demo`, mở **Túi mực số** và chuyển 3 triệu đồng mô phỏng với hai tín hiệu mặc định. Người gửi theo dõi giao dịch của mình và có thể bấm **Tôi bị ép chuyển tiền**. Đăng nhập `friend_demo` ở tab riêng để xem khoản đến cùng trạng thái thanh toán. Ví người nhận trong các lượt mới là `friend_demo`; nếu chính tài khoản này gửi thì người nhận là `user_demo`.

Trong tab riêng, đăng nhập bằng tài khoản nhân viên được giao rồi mở **Radar dòng tiền → Hồ sơ Radar được giao**. Chỉ người phụ trách được xem sơ đồ, xuất dữ liệu hoặc xác minh. Khi đang theo dấu, thử chia từ B sang năm ví rồi thử thanh toán từ C tại cửa hàng. Quay lại tab người gửi để xem số tiền hoàn. Nếu người gửi đã báo bị ép chuyển, nhân viên xác minh hồ sơ trước khi chọn hoàn hoặc thanh toán.

Trong **Trợ lý AI**, chọn khoản tiền đến đáng ngờ, gửi ảnh hoặc tin nhắn rồi chọn **Thử chuyển trả với Túi mực số** để mở giao dịch mô phỏng liên kết với hồ sơ. Từ **Các lượt đã chuyển**, mở lại cuộc trò chuyện hoặc báo bị ép chuyển cho từng khoản. Nhân viên có thể mở hồ sơ AI từ Radar. Nếu nhân viên kết luận nguy hiểm, hệ thống chặn chuyển trả gắn với khoản tiền đến đó. Khoản đã thanh toán có thể được chọn trong Trợ lý để gửi tra soát.

**Bắt đầu phiên mới** cho phép thử lượt khác ngay cả khi lượt cũ đang được xác minh. Mỗi lượt có số dư mô phỏng riêng và vẫn xuất hiện trong danh sách sau khi bắt đầu lượt tiếp theo. Hồ sơ Radar gắn với hồ sơ AI ưu tiên cùng nhân viên được giao. Các lượt độc lập mới mặc định về nhân viên demo đầu tiên để dễ kiểm tra song song. SQLite lưu trạng thái sau mỗi thao tác và Radar cập nhật qua kênh sự kiện SSE. Thu hồi dựa vào tiền còn giữ tại nguồn.

### Huấn luyện lại mô hình (tùy chọn)

```powershell
$env:PYTHONPATH="."
python ml/data_gen/gen_dataset.py        # sinh ml/data/dataset.csv
python ml/train/train_logreg.py
python ml/train/train_linreg.py
python ml/train/train_unsupervised.py    # Isolation Forest + K-Means
python ml/data_gen/gen_screenshots.py    # ảnh huấn luyện + docs/samples
python ml/train/train_cnn.py
```

Báo cáo nằm ở `ml/reports/` (`summary.md` là bản tổng hợp).

Đánh giá cả hệ thống với 20 tình huống viết riêng bằng `python -m ml.eval.evaluate_scamshield` từ thư mục gốc. Script dùng cơ sở dữ liệu tạm và chế độ trả lời mẫu. Có Tesseract cùng gói `vie` thì phép thử đo được cả nhận dạng chữ trong ảnh. Xem [kết quả so sánh luật người lạ với điểm tổng](ml/eval/scamshield_results.md).

### Cập nhật kho kiến thức cho chatbot (tùy chọn)

Để tìm ý tưởng phát triển sản phẩm, chạy `.venv/Scripts/python.exe -m ml.knowledge.watch` từ thư mục gốc. Xem nguồn, trích đoạn mới và giả thuyết trong `data/research/ideas.json`. Bộ theo dõi so sánh nội dung, dùng bốn nhóm từ khóa và ghi cả những thay đổi cần đọc thủ công. Báo cáo tách riêng khỏi dữ liệu huấn luyện và kho chatbot.

Trên Windows, chạy `.\scripts\schedule_research.ps1` để đăng ký lịch mỗi giờ trong phiên đăng nhập. Mặc định chỉ đọc các bản lưu trong `ml/knowledge/raw`. Khi muốn dùng WaterCrawl trực tuyến, đặt `WATERCRAWL_API_KEY` trong môi trường tài khoản chạy lịch và đăng ký lại với hạn mức, ví dụ `.\scripts\schedule_research.ps1 -Daily 1 -Monthly 10`. Mỗi lượt được cấp cho một trang trong danh sách `PAGES`, luân phiên theo thời điểm tải, sau khi kiểm tra robots.txt. Hạn mức dùng ngày/tháng UTC và được lưu trong `data/research/watch.db`. Giữ file này để bảo toàn bộ đếm. Dừng lịch bằng `Disable-ScheduledTask -TaskName ScamShield-Research`.

`ml/knowledge/corpus.jsonl` đã có sẵn và được đóng vào image. Chỉ cần chạy lại khi muốn cập nhật:

```powershell
$env:WATERCRAWL_API_KEY = "<key>"                       # không ghi key vào file của dự án
python -m ml.knowledge.crawl_watercrawl --check          # kiểm tra robots.txt các nguồn
python -m ml.knowledge.crawl_watercrawl                  # tải về ml/knowledge/raw/ (tốn credit WaterCrawl)
python -m ml.knowledge.crawl_watercrawl --reprocess      # làm sạch, lọc lại, không gọi API
python -m ml.knowledge.build_corpus                      # cắt đoạn -> corpus.jsonl
python -m ml.knowledge.inspect_raw --full 1              # xem chất lượng
```

## Triển khai (AWS EC2)

1. Tạo EC2 Ubuntu 22.04/24.04 (t3.large trở lên, 30 GB), gắn instance profile `hackathon-bedrock-ec2`, mở cổng 80/443, cổng 22 chỉ cho IP của nhóm.
2. **Container cần metadata hop limit = 2** để lấy quyền IAM role (mặc định IMDSv2 là 1, Bedrock sẽ báo `Unable to locate credentials`). Chạy trong CloudShell:
   `aws ec2 modify-instance-metadata-options --instance-id <id> --http-put-response-hop-limit 2 --http-tokens required`
3. Chép mã nguồn lên EC2, tạo `.env` (sao từ `.env.example`, đặt `LLM_PROVIDER=bedrock`, `BEDROCK_MODEL_ID=<model hoặc inference profile>`), rồi chạy `bash deploy/ec2_setup.sh`. Script cài Docker, sinh `SECRET_KEY` ngẫu nhiên nếu còn giá trị mẫu, từ chối chạy nếu `.env` có khóa AWS, build, chờ health check và gọi thử Bedrock.
4. HTTPS (khi có tên miền trỏ về IP EC2): `DOMAIN=ten-mien bash deploy/ec2_setup.sh`. Caddy tự xin chứng chỉ Let's Encrypt.
5. Kiểm tra lại Bedrock bất cứ lúc nào: `sudo docker compose exec app python scripts/check_bedrock.py --list`.

Container tự khởi động lại khi máy reset (`restart: unless-stopped`). Không đặt khóa AWS trong mã hay `.env`; Bedrock dùng IAM role của instance. Nếu Bedrock lỗi hoặc chưa cấu hình, chatbot trả lời bằng mẫu dựa trên kết quả mô hình (điểm rủi ro không đổi).

### Đóng gói nộp bài

`python scripts/make_zip.py` tạo `dist/ScamShield-source.zip`. Script loại `.env`, khóa, `.venv`, `node_modules`, dữ liệu sinh lại được (`ml/data/`, `ml/knowledge/raw/`), DB và ảnh upload, rồi quét khóa riêng, khóa AWS và API key; phát hiện là dừng. `powershell -File scripts/build_pdfs.ps1 -Url <URL công khai>` xuất `docs/huong-dan.pdf` và `docs/slide.pdf`.

## Công nghệ và kiến trúc AI

Một container FastAPI phục vụ API và frontend đã build, dữ liệu SQLite.

| Thành phần                                                   | Vai trò                                                                                      |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| Rule engine 5 điều kiện                                      | Cảnh báo "người lạ" khi thỏa từ 3 điều kiện (cấu hình được)                                  |
| Logistic Regression (TF-IDF ký tự + từ, đặc trưng giao dịch) | P(lừa đảo) từ tin nhắn và nội dung chuyển khoản                                              |
| Linear Regression                                            | Điểm rủi ro liên tục 0-100                                                                   |
| CNN nhỏ (PyTorch, CPU)                                       | Phân loại ảnh: đe dọa/đòi nợ, "chuyển nhầm", biên lai giả, bình thường                       |
| Tesseract `vie` (dự phòng: LLM đọc ảnh)                      | Lấy chữ từ ảnh                                                                               |
| Isolation Forest, K-Means, NetworkX                          | Giao dịch bất thường, cụm và nhóm đồng bọn gợi ý                                             |
| Tra cứu SĐT                                                  | Danh sách đen nội bộ + adapter giả lập nhà mạng (không phải dữ liệu thật)                    |
| LLM (Amazon Bedrock)                                         | Chỉ sinh lời giải thích và hội thoại. **Không quyết định điểm**                              |
| Kho kiến thức (RAG, TF-IDF n-gram ký tự)                     | Lấy tối đa 3 đoạn khuyến cáo chính thống liên quan để LLM dẫn nguồn. Chạy sau khi đã có điểm |

Điểm tổng = tổ hợp có trọng số (`config.yaml`) của các thành phần ML và tra cứu SĐT, được tính trước khi gọi LLM. SĐT trong danh sách đen đặt ca ở mức Cao. Nội dung tin nhắn, OCR và tài liệu tham khảo được xem là dữ liệu trong các khối phân tách (`<du_lieu_nguoi_dung>`, `<tai_lieu_tham_khao>`), không phải lệnh; thẻ phân tách và ký tự ẩn bị xóa khỏi dữ liệu. Câu trả lời của LLM bị lọc theo câu: bỏ câu xúi chuyển tiền, quét mã, khẳng định chắc chắn hoặc đòi OTP (câu phủ định như "không nên chuyển lại tiền" được giữ), và bỏ câu chứa số điện thoại hay đường link không có trong dữ liệu đầu vào hoặc kênh chính thức của MoMo. Bedrock có thời gian chờ 5 s kết nối / 20 s đọc, lỗi thì dùng bản mẫu. Mỗi tài khoản tối đa 20 tin/phút, toàn hệ thống 60 tin/phút (`config.yaml`) để bảo vệ credit Bedrock. Có test xác nhận bật/tắt kho kiến thức không làm đổi điểm.

## Bảo mật và quyền riêng tư

Phân quyền theo vai trò (người dùng chỉ thấy dữ liệu của mình, nhân viên chỉ thấy ca được gán hoặc thuộc ca trực của họ). Mật khẩu băm bcrypt, JWT hạn 60 phút. Ảnh chỉ xử lý khi người dùng tích đồng ý, giới hạn 5 MB và PNG/JPEG, kiểm tra nội dung thực của tệp, tên tệp do hệ thống tạo. SĐT được che một phần ở giao diện người dùng. Nhật ký hành động của nhân viên được lưu.

**Đăng nhập:** sai 5 lần trong 15 phút (cùng tên đăng nhập, cùng IP) thì tạm khóa 15 phút; từ lần thứ 2 hiện số lần còn lại; khi khóa, mật khẩu đúng cũng bị từ chối và giao diện gợi ý "Quên mật khẩu". Khóa theo cặp tên đăng nhập + IP để người khác không khóa được tài khoản dùng thử của giám khảo; một IP sai 20 lần (mọi tên đăng nhập) cũng bị khóa. Sai tên hay sai mật khẩu đều cùng một thông báo và cùng thời gian phản hồi. Ngưỡng trong `config.yaml` (`security`).

**Quên mật khẩu:** nhập tên đăng nhập + SĐT đăng ký, mã 6 số gửi qua SMS (**adapter giả lập**, ghi vào nhật ký máy chủ, không gửi thật), hiệu lực 10 phút, sai 5 lần thì hủy mã, chỉ lưu băm HMAC của mã. Phản hồi không cho biết tài khoản có tồn tại hay không. Tài khoản dùng thử dùng chung không đặt lại được (tránh một người đổi mật khẩu làm hỏng demo của người khác). Đặt lại thành công thì mở khóa đăng nhập.

**Chống tốn chi phí:** Bedrock có ngân sách ngày lưu trong DB (`llm_budget`: mặc định 300 lượt và 300.000 token/ngày, giờ Việt Nam; hết thì chatbot dùng bản trả lời mẫu tới 00:00, điểm rủi ro không đổi; nút đặt lại demo không xóa bộ đếm). Nhân viên xem mức dùng tại `GET /staff/llm-usage`. Chatbot 20 tin/phút mỗi tài khoản, 60 tin/phút toàn hệ thống; mô phỏng 10 lần/phút; mọi API 1200 yêu cầu/phút mỗi IP (cao vì nhiều giám khảo có thể dùng chung một IP công cộng, chỉnh tại `security.api_rate_per_ip_per_min`). Script WaterCrawl có trần credit mỗi lượt (`--max-pages 40 --max-searches 12`, xem ước tính bằng `--dry-run`). Nên đặt thêm cảnh báo AWS Budgets cho tài khoản AWS.

## Tài sản, thư viện và công cụ AI

- **Dữ liệu:** toàn bộ dữ liệu huấn luyện do nhóm tự sinh (mẫu + biến thể tin nhắn tiếng Việt, ảnh chụp màn hình bằng Pillow, giao dịch mô phỏng theo lược đồ cột của PaySim). **PaySim (Kaggle, Lopez-Rojas et al.) chưa được tải về**: `gen_dataset.py` dùng file PaySim nếu đặt tại `ml/data_raw/PS_20174392719_1491204439457_log.csv`, nếu không thì sinh cột cùng tên theo phân phối log-normal và ghi `amount_source: synthetic-paysim-like`. Bộ Credit Card Fraud (ULB) không dùng vì các cột đã qua PCA. Kiểm tra giấy phép PaySim trước khi dùng bản thật.
- **Thư viện mở:** FastAPI, SQLAlchemy, Pydantic, PyJWT, bcrypt, scikit-learn, PyTorch, NetworkX, pandas, NumPy, Pillow, pytesseract (Tesseract OCR), boto3, React, Vite. Triển khai: Docker, Caddy (HTTPS).
- **Phông chữ:** Segoe UI/Arial (chạy máy cục bộ) hoặc DejaVu Sans (container) chỉ dùng khi sinh ảnh mô phỏng.
- **Dịch vụ AI:** Amazon Bedrock (`ap-southeast-1`, model đặt qua `BEDROCK_MODEL_ID`) qua IAM role.
- **Thu thập kiến thức:** [WaterCrawl](https://github.com/watercrawl/watercrawl) (bản cloud, client `watercrawl-py`) để tải và trích nội dung chính. Script kiểm tra robots.txt theo RFC 9309 cho `*`, `Scrapy` và các bot AI (GPTBot, ClaudeBot, CCBot, Google-Extended) trước mỗi trang, và chỉ nhận đúng domain đã duyệt.
- **Nguồn kiến thức của chatbot** (trang công khai, tải ngày 27-28/11/2026, mỗi đoạn giữ URL gốc và hiển thị link nguồn cho người dùng): Cổng thông tin Bộ Công an (bocongan.gov.vn), Công an tỉnh Ninh Bình (congan.ninhbinh.gov.vn), trang Hỏi đáp của MoMo (momo.vn/hoi-dap), Báo Chính phủ (baochinhphu.vn), Báo Nhân Dân (nhandan.vn). Chỉ lưu đoạn trích ngắn để truy xuất, không tái xuất bản toàn văn. **Không dùng**: tinnhiemmang.vn và vietnam.vn (robots.txt chặn bot AI), vnexpress.net (chặn Scrapy, nội dung có bản quyền).
- **Công cụ AI hỗ trợ phát triển:** Kiro (trợ lý lập trình AI) được dùng để viết spec, kế hoạch và mã nguồn. Mã đã được chạy kiểm thử.
- **Giao diện web:** dùng biểu tượng Lucide, phông Plus Jakarta Sans (Fontsource, SIL OFL 1.1) và ảnh [shield-glass.webp](frontend/src/shared/assets/shield-glass.webp) từ ImageGen tích hợp. Prompt mô tả khiên kính mờ 3D với viền vát, dấu kiểm xanh ngọc và hai vòng mảnh, có ánh tím nhẹ ở cạnh, nền trong suốt và không có chữ.

## Giới hạn

- Dữ liệu mô phỏng nên số liệu rất cao ở tập cùng phân phối và giảm mạnh ở tập viết tay khác mẫu (xem `ml/reports/summary.md`).
- CNN đạt 100% trên ảnh sinh vì dấu hiệu thị giác quá dễ, chưa kiểm chứng trên ảnh thật.
- Adapter nhà mạng/cơ quan chức năng là giả lập. Không tạm giữ hay hoàn tiền thật.
- Gắn cờ tài khoản chỉ chặn chuyển khoản đi trong ví mô phỏng.
- Lịch trực demo: mọi nhân viên trực cả 3 ca để giám khảo luôn thấy ca. Ca vẫn được gán cho người ít việc nhất.
- Tài khoản demo công khai dùng chung dữ liệu. Khi bật nút "Đặt lại dữ liệu demo" trên bản thử riêng, thao tác sẽ xóa dữ liệu toàn cục.
- Kho kiến thức nhỏ (122 đoạn từ 26 trang) và chưa có toàn văn điều luật: WaterCrawl không trích được vbpl.vn, thuvienphapluat.vn. Chatbot được dặn không nêu điều luật hay mức phạt không có trong tài liệu. Quốc hội đã thông qua Bộ luật Hình sự sửa đổi có hiệu lực từ 01/3/2027, mức phạt trong các bài trích có thể thay đổi.

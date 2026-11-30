# Nhật ký thực hiện các việc còn lại

Tài liệu này ghi các việc làm sau lần kiểm thử ngày 28/11, theo danh sách trong [`specs/001-scamshield/tasks.md`](../specs/001-scamshield/tasks.md). Mỗi mục ghi đã làm gì, kết quả ra sao, và việc nào cần người trong nhóm tự làm vì cần tài khoản AWS, người thử thật hoặc quay màn hình.

## 1. Đã làm

### 1.1 Sửa tài liệu

| Việc | File | Chi tiết |
|---|---|---|
| Xóa dòng rác cuối README | `README.md` | Dòng `#   m o m o v 2` là chữ UTF-16 bị ghi nối vào file UTF-8 (thường do `echo "# momov2" >> README.md` trong PowerShell 5). Đã cắt đúng phần byte đó, phần còn lại giữ nguyên. |
| Sửa giới hạn API theo IP | `README.md` | README ghi 300 yêu cầu/phút, nhưng `config.yaml` đặt `api_rate_per_ip_per_min: 1200` (mã đọc ở `backend/app/main.py`). Đã sửa README thành 1200 và nêu lý do: nhiều giám khảo có thể dùng chung một IP. |
| Ánh xạ đường dẫn cũ | `specs/001-scamshield/tasks.md` | Danh sách việc còn ghi bố cục cũ (`backend/app/services/...`, `api/...`, `frontend/src/pages/*.tsx`). Đã thêm bảng ánh xạ sang `backend/app/modules/...` ở đầu file, không sửa từng dòng để giữ lịch sử kế hoạch. |

### 1.2 T061: rà soát ngưỡng và trọng số

Quét ngưỡng cảnh báo từ 30 đến 70 trên 20 ca của `ml/eval/scamshield_results.md`. Bảng kết quả và lý do nằm trong [`ml/reports/summary.md`](../ml/reports/summary.md), mục "Rà soát ngưỡng (T061)".

**Quyết định: giữ ngưỡng 35/65 và trọng số hiện tại.** Điểm của ca lừa đảo và ca hợp lệ chồng lên nhau trong khoảng 32-70. Nâng ngưỡng Trung bình lên 40 bớt 3 cảnh báo nhầm nhưng bỏ sót thêm 1 ca lừa đảo. Mức chênh chỉ 1-3 ca trên bộ thử 20 ca do nhóm tự soạn, nên chỉnh theo bộ này là khớp quá mức. Muốn đổi ngưỡng thì sửa `risk.thresholds` trong `config.yaml`, không cần huấn luyện lại.

### 1.3 Chạy lại kiểm thử

Máy phát triển chỉ có Python 3.14, trong khi dự án cần 3.11 hoặc 3.12 vì PyTorch. Để không cài thêm Python vào máy, mọi bài test Python chạy trong image Docker của dự án, với mã nguồn gắn vào ở chế độ chỉ đọc:

```powershell
docker build -t scamshield:local .
docker run --rm -e LLM_PROVIDER=template -e PYTHONPATH=/src:/src/backend `
  -v "${PWD}:/src:ro" -w /src/backend scamshield:local python -m pytest -q -p no:cacheprovider
```

KẾT_QUẢ_KIỂM_THỬ

## 2. Việc nhóm cần tự làm

Các bước dưới đây cần tài khoản AWS, tên miền, người thử thật hoặc quay màn hình. Làm theo thứ tự.

### Bước 1. Thu hồi khóa RSA đã gửi trong chat (T005)

Khóa đã lộ trong chat thì coi như mất. Chủ tài khoản gỡ khóa đó khỏi mọi nơi đang dùng: `~/.ssh/authorized_keys` trên máy chủ, EC2 Key Pair (Console → EC2 → Key Pairs → Delete), GitHub/GitLab (Settings → SSH keys). Tạo khóa mới nếu cần. Script `scripts/make_zip.py` đã quét và không thấy khóa riêng trong mã nguồn.

### Bước 2. Kiểm tra Bedrock (T001)

Trong AWS CloudShell, region `ap-southeast-1`:

```bash
aws bedrock list-inference-profiles --region ap-southeast-1 --query "inferenceProfileSummaries[].inferenceProfileId" --output table
aws bedrock-runtime converse --region ap-southeast-1 --model-id global.amazon.nova-2-lite-v1:0 \
  --messages '[{"role":"user","content":[{"text":"Xin chào, trả lời một câu tiếng Việt."}]}]'
```

`config.yaml` đang dùng `global.amazon.nova-2-lite-v1:0`. Nếu lệnh thứ hai lỗi `AccessDenied` hoặc `ValidationException`, chọn một model khác trong danh sách và ghi vào `BEDROCK_MODEL_ID` trong `.env` ở Bước 4.

### Bước 3. Tạo EC2 (T002)

- Ubuntu 22.04 hoặc 24.04, `t3.large`, đĩa 30 GB.
- Gắn instance profile `hackathon-bedrock-ec2`.
- Security group: mở 80 và 443 cho mọi nơi, 22 chỉ cho IP của nhóm.
- Đặt metadata hop limit bằng 2, nếu không container sẽ báo `Unable to locate credentials` khi gọi Bedrock:

```bash
aws ec2 modify-instance-metadata-options --instance-id <id> --http-put-response-hop-limit 2 --http-tokens required
```

### Bước 4. Deploy (T003, T067)

Trên máy Windows, tạo gói mã nguồn: `python scripts/make_zip.py` (ra `dist/ScamShield-source.zip`). Chép lên EC2 rồi chạy:

```bash
scp -i <khoa.pem> dist/ScamShield-source.zip ubuntu@<ip>:~
ssh -i <khoa.pem> ubuntu@<ip>
sudo apt-get install -y unzip && unzip ScamShield-source.zip && cd ScamShield
cp .env.example .env
nano .env        # LLM_PROVIDER=bedrock, BEDROCK_MODEL_ID=<model ở Bước 2>, giữ DEMO_ENABLE_RESET=0
bash deploy/ec2_setup.sh                              # HTTP cổng 80
# hoặc khi có tên miền trỏ về IP EC2:
DOMAIN=<ten-mien> bash deploy/ec2_setup.sh            # HTTPS qua Caddy
```

Script tự sinh `SECRET_KEY`, từ chối chạy nếu `.env` có khóa AWS, build, chờ health check và gọi thử Bedrock. Nếu Bedrock lỗi, chatbot vẫn chạy bằng câu trả lời mẫu, điểm rủi ro không đổi.

### Bước 5. Điền URL và xuất lại PDF (T074, T075)

Trên Windows, ở thư mục gốc dự án:

```powershell
powershell -File scripts/build_pdfs.ps1 -Url https://<url-cong-khai>
```

Script thay chỗ `ĐIỀN_URL_CÔNG_KHAI_SAU_KHI_DEPLOY` trong `docs/huong-dan.html` và `docs/slide.html` rồi xuất `docs/huong-dan.pdf` (1 trang) và `docs/slide.pdf` (10 trang). Sửa tay dòng `URL:` trong mục "Dùng thử nhanh" của `README.md`. Nhóm đọc lại slide trước khi nộp vì slide không sửa được sau khi nộp.

### Bước 6. Kiểm tra trên URL thật (T068, T070)

- Mở URL bằng điện thoại dùng 4G (không dùng Wi-Fi của nhóm). Đăng nhập `user_demo` và chạy 4 bước trong hướng dẫn.
- Từ máy Windows, chạy đối chiếu 8 tiêu chí. Script tạo dữ liệu thử trên bản đang chạy và ghi đè `docs/ket-qua-kiem-thu.md`:

```powershell
docker run --rm -v "${PWD}:/src" -w /src scamshield:local python backend/tests/check_success_criteria.py https://<url-cong-khai>
```

- SC-001 cần một người chưa biết sản phẩm, chỉ cầm PDF hướng dẫn, tự làm 4 bước. Bấm giờ, mục tiêu dưới 1 phút. Ghi tên và thời gian vào `docs/ket-qua-kiem-thu.md`.

### Bước 7. Quay video (T073)

Làm theo [`docs/kich-ban-video.md`](kich-ban-video.md), quay trên URL công khai, xuất `docs/demo.mp4` dài tối đa 3:00. Kiểm tra độ dài bằng `ffprobe` như ghi trong kịch bản.

### Bước 8. Đóng băng và nộp (T069, T080-T082)

1. Sáng ngày nộp: mở URL, đăng nhập cả 3 tài khoản, xem dung lượng đĩa EC2 (`df -h`) và credit AWS.
2. Chạy lại `python scripts/make_zip.py` ngay trước khi nộp. Script dừng nếu thấy khóa hoặc bí mật.
3. Nộp 4 thành phần: URL kèm `docs/huong-dan.pdf`, `dist/ScamShield-source.zip`, `docs/slide.pdf`, `docs/demo.mp4`. Giữ một bản sao trên máy khác.

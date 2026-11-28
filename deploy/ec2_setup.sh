#!/usr/bin/env bash
# Cài và chạy ScamShield trên EC2 Ubuntu 22.04/24.04 (T067).
# Cách dùng (trên EC2, trong thư mục mã nguồn đã giải nén):
#   bash deploy/ec2_setup.sh                 # HTTP trên cổng 80
#   DOMAIN=scamshield.example.com bash deploy/ec2_setup.sh   # HTTPS tự động qua Caddy (cần bản ghi DNS trỏ về IP EC2)
set -euo pipefail
cd "$(dirname "$0")/.."

log() { printf '\n==> %s\n' "$*"; }

# 1. Docker Engine + compose plugin (repo chính thức của Docker)
if ! command -v docker >/dev/null 2>&1; then
  log "Cài Docker"
  sudo apt-get update -y
  sudo apt-get install -y ca-certificates curl
  sudo install -m 0755 -d /etc/apt/keyrings
  sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  sudo chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
  sudo apt-get update -y
  sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  sudo systemctl enable --now docker
fi
DOCKER="sudo docker"

# 2. .env: tạo nếu chưa có, luôn sinh SECRET_KEY ngẫu nhiên mới thay cho giá trị mẫu
if [ ! -f .env ]; then
  log "Tạo .env từ .env.example"
  cp .env.example .env
fi
if grep -q '^SECRET_KEY=doi-gia-tri' .env || ! grep -q '^SECRET_KEY=.\{32,\}' .env; then
  key=$(openssl rand -base64 48 | tr -d '\n/+=' | cut -c1-64)
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${key}|" .env
  echo "Đã sinh SECRET_KEY mới."
fi
chmod 600 .env
if grep -Eq '^(AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY)=.+' .env; then
  echo "LỖI: .env chứa khóa AWS. Xóa đi, EC2 dùng IAM role." >&2; exit 1
fi

# 3. Kiểm tra IMDS hop limit: container (mạng bridge) cần >= 2 để lấy quyền IAM role
TOKEN=$(curl -s -m 3 -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' || true)
if [ -n "$TOKEN" ]; then
  IID=$(curl -s -m 3 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id)
  ROLE=$(curl -s -m 3 -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/iam/security-credentials/ || true)
  echo "Instance: $IID  IAM role: ${ROLE:-<CHƯA GẮN>}"
  [ -z "$ROLE" ] && echo "CẢNH BÁO: chưa gắn instance profile, chatbot sẽ dùng bản trả lời mẫu."
  echo "Nếu bước kiểm tra Bedrock báo 'Unable to locate credentials', chạy (từ CloudShell):"
  echo "  aws ec2 modify-instance-metadata-options --instance-id $IID --http-put-response-hop-limit 2 --http-tokens required"
fi

# 4. Build và chạy
COMPOSE="$DOCKER compose -f docker-compose.yml"
if [ -n "${DOMAIN:-}" ]; then
  log "Bật HTTPS cho $DOMAIN qua Caddy"
  export DOMAIN
  COMPOSE="$COMPOSE -f deploy/docker-compose.https.yml"
fi
log "Build và khởi động (lần đầu mất 5-10 phút)"
$COMPOSE up -d --build

# 5. Chờ health check
log "Chờ ứng dụng sẵn sàng"
for _ in $(seq 1 40); do
  if $COMPOSE exec -T app python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')" >/dev/null 2>&1; then
    echo "Ứng dụng đã chạy."; break
  fi
  sleep 3
done

if $COMPOSE exec -T app python -c 'import os, sys; sys.exit(os.environ.get("LLM_PROVIDER") != "bedrock")'; then
  log "Kiểm tra Bedrock"
  $COMPOSE exec -T app python scripts/check_bedrock.py || echo "Bedrock chưa sẵn sàng: chatbot dùng bản trả lời mẫu cho tới khi sửa xong."
fi

PUBLIC_IP=$(curl -s -m 3 -H "X-aws-ec2-metadata-token: ${TOKEN:-}" http://169.254.169.254/latest/meta-data/public-ipv4 || true)
log "Xong. Mở: ${DOMAIN:+https://$DOMAIN}${DOMAIN:-http://$PUBLIC_IP}"
echo "Nhật ký: $COMPOSE logs -f app"

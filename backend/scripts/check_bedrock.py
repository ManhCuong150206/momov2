"""Kiểm tra quyền AWS và gọi thử Bedrock (T001, T003). Chạy trong container trên EC2:

    docker compose exec app python scripts/check_bedrock.py
    docker compose exec app python scripts/check_bedrock.py --list    # liệt kê model hỗ trợ tiếng Việt/ảnh

Dùng IAM role của instance. Không cần (và không được) đặt khóa AWS.
"""
import argparse
import os
import sys
import time


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="liệt kê model text+image trong region")
    ap.add_argument("--model", default=os.environ.get("BEDROCK_MODEL_ID", ""))
    args = ap.parse_args()
    region = os.environ.get("AWS_REGION", "ap-southeast-1")

    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

    try:
        ident = boto3.client("sts", region_name=region).get_caller_identity()
        arn = ident["Arn"]
        print(f"[OK ] Có quyền AWS: {arn.split(':')[-1]}")
        if ":assumed-role/" not in arn:
            print("[WARN] Không phải IAM role của instance. Trên EC2 không nên dùng khóa người dùng.")
    except NoCredentialsError:
        print("[FAIL] Không tìm thấy quyền AWS.\n"
              "  - Kiểm tra EC2 đã gắn instance profile (vd. hackathon-bedrock-ec2).\n"
              "  - Container cần metadata hop limit = 2:\n"
              "    aws ec2 modify-instance-metadata-options --instance-id <id> --http-put-response-hop-limit 2 --http-tokens required")
        return 2
    except (BotoCoreError, ClientError) as e:
        print(f"[FAIL] STS lỗi: {e}")
        return 2

    if args.list:
        try:
            ms = boto3.client("bedrock", region_name=region).list_foundation_models(byOutputModality="TEXT")["modelSummaries"]
            for m in ms:
                if "IMAGE" in m.get("inputModalities", []):
                    print(f"  {m['modelId']:<55} {','.join(m.get('inferenceTypesSupported', []))}")
            print("Model chỉ hỗ trợ INFERENCE_PROFILE thì dùng ID có tiền tố apac./global. (xem: aws bedrock list-inference-profiles)")
        except (BotoCoreError, ClientError) as e:
            print(f"[WARN] Không liệt kê được model (role có thể chỉ có quyền gọi model): {e}")

    if not args.model:
        print("[FAIL] Chưa có BEDROCK_MODEL_ID trong .env")
        return 3
    rt = boto3.client("bedrock-runtime", region_name=region)
    t = time.time()
    try:
        r = rt.converse(modelId=args.model, messages=[{"role": "user", "content": [{"text": "Trả lời đúng một câu tiếng Việt: chuyển nhầm tiền là gì?"}]}],
                        inferenceConfig={"maxTokens": 80, "temperature": 0})
        text = r["output"]["message"]["content"][0]["text"]
        print(f"[OK ] converse {args.model} ({time.time() - t:.1f}s): {text.strip()[:200]}")
    except (BotoCoreError, ClientError) as e:
        print(f"[FAIL] converse {args.model}: {e}")
        print("  AccessDenied: role chưa được cấp model này. ValidationException về on-demand: dùng inference profile ID.")
        return 4
    try:
        n = sum(1 for ev in rt.converse_stream(modelId=args.model, messages=[{"role": "user", "content": [{"text": "Đếm từ 1 đến 5."}]}],
                                               inferenceConfig={"maxTokens": 40})["stream"] if "contentBlockDelta" in ev)
        print(f"[OK ] converse_stream: {n} mảnh")
    except (BotoCoreError, ClientError) as e:
        print(f"[FAIL] converse_stream: {e}")
        return 5
    print("Bedrock sẵn sàng. Đặt LLM_PROVIDER=bedrock trong .env rồi: docker compose up -d")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

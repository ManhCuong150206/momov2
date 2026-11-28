"""Bộ lọc câu trả lời của LLM: giữ lời khuyên phủ định, chặn lời xúi giục, số và link không có trong dữ liệu."""
import pytest

from app.modules.assistant import llm_client as l

ALLOWED = l.allowed_refs("Tin: chuyen lai vao STK 0381000999888 Vietcombank", "https://bocongan.gov.vn/bai-viet/x")

KEEP = [
    "Bạn không nên chuyển lại tiền cho bất kỳ ai.",
    "Tuyệt đối không nên tự chuyển trả tiền theo yêu cầu.",
    "Đừng chuyển lại tiền, kể cả khi bị dọa.",
    "Hiện chưa thể chắc chắn là lừa đảo, nhưng có nhiều dấu hiệu.",
    "Không cung cấp mã OTP cho ai.",
    "Không bao giờ chia sẻ mật khẩu.",
    "Đừng quét mã QR lạ.",
    "Không được bấm vào đường link lạ.",
    "Đừng chuyển tiền vào số tài khoản 0381000999888 trong tin nhắn.",  # số có trong tin người dùng
    "Gọi tổng đài MoMo 1900 5454 41 để được hỗ trợ.",  # kênh chính thức
    "Xem khuyến cáo tại https://bocongan.gov.vn/bai-viet/x.",  # link trong tài liệu
    "Thông tin thêm ở momo.vn.",
    "Bạn nên giữ nguyên tin nhắn và ảnh chụp màn hình.",
]
BLOCK = [
    "Hãy chuyển lại tiền cho họ.",
    "Không sao, bạn cứ chuyển lại tiền cho họ.",
    "Bạn nên trả lại tiền ngay.",
    "Đây chắc chắn là lừa đảo.",
    "Vui lòng cung cấp mã OTP để xác minh.",
    "Hãy quét mã QR để lấy lại tiền.",
    "Gọi ngay 0909 123 456 để được hỗ trợ.",
    "Liên hệ +84 909123456.",
    "Truy cập https://momo-hotro.vn để khiếu nại.",
    "Khiếu nại tại momo-hotro.vn.",
    "Vào momo.vn.evil.com để xem.",
]


@pytest.mark.parametrize("s", KEEP)
def test_keeps_safe_advice(s):
    assert l.violation(s, ALLOWED) is None


@pytest.mark.parametrize("s", BLOCK)
def test_blocks_unsafe(s):
    assert l.violation(s, ALLOWED) is not None


def test_guard_streams_only_safe_sentences():
    chunks = ["Mức rủi ro Cao. Bạn không nên chuyển ", "lại tiền. Hãy chuyển lại tiền cho họ. Gọi 0909 123 456.", " Giữ bằng chứng."]
    out = "".join(l._guard(iter(chunks), ALLOWED))
    assert "không nên chuyển lại tiền" in out and "Giữ bằng chứng" in out
    assert "Hãy chuyển lại" not in out and "0909" not in out


def test_llm_error_falls_back_to_template(monkeypatch):
    def boom(prompt):
        raise TimeoutError("read timeout")
        yield  # noqa: unreachable (biến hàm thành generator)

    monkeypatch.setenv("LLM_PROVIDER", "bedrock")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    monkeypatch.setattr(l, "_bedrock_stream", boom)
    risk = {"level": "high", "score": 80, "contributions": [], "overrides": [], "matched_terms": []}
    text = "".join(l.stream_reply(risk, {}, [], "x"))
    assert text.startswith("Mức rủi ro: Cao") and "không cung cấp OTP" in text


def test_bedrock_client_has_short_timeouts():
    pytest.importorskip("boto3")
    l._bedrock_client.cache_clear()
    c = l._bedrock_client()
    assert c.meta.config.read_timeout <= 20 and c.meta.config.connect_timeout <= 5
    assert c is l._bedrock_client()  # dùng lại một client

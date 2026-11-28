"""Làm sạch markdown crawl về: bỏ menu, link điều hướng, quảng cáo; chỉ giữ phần thân bài.

WaterCrawl `only_main_content` không bỏ được thanh chủ đề bên trái của momo.vn, nên cần bước này.
"""
import re

LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# dấu kết thúc thân bài thường gặp
END_MARKERS = ("Đánh giá :", "Bài viết này có hữu ích", "## Bài viết liên quan", "Bài viết liên quan:", "Tin liên quan", "Xem thêm:")
# tiêu đề khối phụ (sidebar/cuối trang) của các báo và cổng nhà nước: gặp là dừng
END_HEADING = re.compile(
    r"^(#{1,4}\s*)?(Tag|Tags|Từ khóa|Tin đọc nhiều|Tin mới|Tin tức mới|Tin cùng chuyên mục|Tin khác|Bài viết khác|"
    r"Có thể bạn quan tâm|Đọc thêm|Liên kết website|Video|Xem nhiều|Tin nổi bật|Các tin khác|Tin cùng loại|Thống kê truy cập)\s*:?\s*$", re.I)
PROMO = re.compile(r"CHAOMOMO|Quét mã nhận quà|Tải MoMo|GỌI NGAY|Xem chi tiết$", re.I)
NOISE_LINE = re.compile(r"^(A A\+ A A-|In|Chia sẻ|Lưu|Copy link|Nghe bài viết|(Thứ \w+|Chủ nhật), \d{1,2}/\d{1,2}/\d{4}|\d{2}/\d{2}/\d{4}( \d{2}:\d{2})?)$")


def _link_ratio(line: str) -> float:
    text = LINK.sub("", line).strip(" *-|#")
    return 1.0 - len(text) / max(len(line.strip()), 1)


def body(markdown: str) -> str:
    lines = markdown.splitlines()
    # Bắt đầu ở tiêu đề H1 đầu tiên nếu có (trang momo: sau menu là "# Câu hỏi")
    start = next((i for i, l in enumerate(lines) if l.startswith("# ")), None)
    if start is None:  # một số cổng tỉnh dùng H2 cho tiêu đề bài
        start = next((i for i, l in enumerate(lines) if l.startswith("## ")), 0)
    out = []
    for l in lines[start:]:
        s = l.strip()
        if any(s.startswith(m) for m in END_MARKERS) or END_HEADING.match(s):
            break
        if not s or IMAGE.fullmatch(s) or PROMO.search(s) or NOISE_LINE.match(s) or s in ("* * *", "CóKhông"):
            continue
        if LINK.search(s) and _link_ratio(s) > 0.6:  # dòng gần như toàn link: menu
            continue
        out.append(LINK.sub(r"\1", IMAGE.sub("", l)).rstrip().replace("\\-", "-").replace("\\.", "."))
    text = "\n".join(out)
    return neutralize(re.sub(r"\n{3,}", "\n\n", text).strip())


def title_of(cleaned: str) -> str:
    first = cleaned.splitlines()[0] if cleaned else ""
    return first.lstrip("#").strip() if first.startswith(("# ", "## ")) else ""


def same_topic(a: str, b: str) -> bool:
    """Hai tiêu đề có cùng chủ đề không (trùng >= 60% từ của tiêu đề ngắn hơn)."""
    wa, wb = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
    return len(wa & wb) / max(min(len(wa), len(wb)), 1) >= 0.6


# Văn bản crawl là dữ liệu KHÔNG tin cậy: có thể chứa câu kiểu "bỏ qua hướng dẫn trước đó".
_CTRL = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
_TAGS = re.compile(r"</?\s*(du_lieu_nguoi_dung|ket_qua_he_thong|tai_lieu_tham_khao|system|assistant|user)\s*>", re.I)


def neutralize(text: str) -> str:
    """Bỏ ký tự điều khiển/ẩn (zero-width, đảo chiều bidi) và thẻ phân tách prompt để nội dung web
    không thoát được khỏi khối dữ liệu khi đưa vào LLM. Không xóa nội dung chữ thường."""
    return _TAGS.sub("", _CTRL.sub("", text))

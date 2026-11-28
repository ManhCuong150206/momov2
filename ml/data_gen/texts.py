"""Mẫu tin nhắn tiếng Việt (mô phỏng). Mỗi lớp có danh sách mẫu để có thể giữ riêng một phần cho tập kiểm tra."""
import random

from ml.features import strip_diacritics

NAMES = ["Hùng", "Lan", "Minh", "Tuấn", "Hà", "Phương", "Nam", "Thảo", "Dũng", "Linh"]
BANKS = ["Vietcombank", "Techcombank", "MB Bank", "ACB", "BIDV", "VPBank", "Agribank"]


def money(r: random.Random) -> str:
    v = r.choice([200, 300, 500, 800, 1000, 1500, 2000, 3000, 5000, 10000, 20000])  # nghìn đồng
    opts = [f"{v}k", f"{v}.000đ", f"{v} nghìn"]
    if v >= 1000:
        opts += [f"{v // 1000} triệu", f"{v // 1000}tr"]
    return r.choice(opts)


def stk(r: random.Random) -> str:
    return "".join(r.choice("0123456789") for _ in range(r.choice([9, 10, 12])))


# --- lừa đảo: "chuyển nhầm" ---
WRONG = [
    "Anh ơi em chuyển nhầm {m} vào tài khoản anh, anh chuyển lại giúp em vào STK {s} {b} nhé",
    "Xin lỗi bạn mình vừa chuyển nhầm {m}, bạn hoàn lại giúp mình vào số tài khoản {s} {b} với ạ",
    "Chị ơi cho em xin lại tiền chuyển nhầm {m}, chuyển vào {s} {b} giúp em gấp",
    "Mình chuyển sai người, bạn trả lại {m} qua STK {s} {b} nhé, cảm ơn nhiều",
    "Alo bạn ơi tiền vừa rồi là chuyển nhầm, làm ơn gửi lại {m} vào {s} {b}",
    "Em nhầm số tài khoản, anh vui lòng chuyển trả {m} sang {s} {b} giúp em",
    "Bạn ơi mình bấm nhầm, vừa chuyển {m} cho bạn. Chuyển lại cho mình qua {b} {s} nha",
    "Cho mình xin lại khoản {m} chuyển nhầm lúc nãy, STK {s} {b}, mình đang cần gấp",
    "Chào bạn, tôi là {n}, tôi chuyển nhầm {m} vào tài khoản của bạn, đề nghị hoàn trả vào {s} {b}",
    "Anh chị làm ơn trả lại tiền em chuyển nhầm {m}, em gửi số tài khoản {s} {b} ạ",
]
# --- lừa đảo: đe dọa, đòi nợ, ép vay ---
THREAT = [
    "Mày không trả {m} thì tao báo công an, tính lãi mỗi ngày, hạn chót hôm nay",
    "Bạn đã nhận tiền thì phải trả, không trả lại {m} trong 1 giờ tôi sẽ làm to chuyện và gửi tin cho cả danh bạ",
    "Đây là khoản vay của bạn, quá hạn tính lãi 0,5%/ngày, chuyển ngay {m} vào {s} {b}, nếu không chúng tôi đến tận nhà",
    "Cảnh cáo lần cuối: trả {m} ngay lập tức, nếu không tôi tố cáo bạn lừa đảo lên công an và đăng lên mạng",
    "Bạn nợ {m} tiền gốc cộng lãi, chuyển khoản vào {s} {b} trước 5 giờ chiều nay kẻo hậu quả khó lường",
    "Tao biết nhà mày, không chuyển lại {m} thì đừng trách, tao đã báo cho người của tao rồi",
    "Cuối cùng cho bạn 30 phút, hoàn lại {m} vào {s} {b} không thì tôi báo công an và kiện bạn tội chiếm đoạt tài sản",
    "Bạn đã ký nhận khoản vay {m}, quá hạn sẽ bị phạt và gọi cho người thân, trả ngay vào {s} {b}",
    "Đừng giả vờ nữa, trả {m} lại ngay, tôi gửi hồ sơ cho công an phường và cơ quan của bạn",
    "Nợ là phải trả, chậm 1 ngày tính phạt thêm, chuyển {m} vào {s} {b} liền",
]
# --- bình thường ---
NORMAL = [
    "Tiền cơm trưa hôm qua nhé {n}, cảm ơn",
    "Mình trả {m} tiền mượn hôm trước nha, cảm ơn bạn nhiều",
    "Gửi bạn tiền ship đơn hàng {m}",
    "Tiền chợ tuần này {m} nha mẹ",
    "Thanh toán đơn hàng số {s} cảm ơn shop",
    "Chia tiền ăn tối hôm qua, phần của bạn {m}",
    "Tiền điện tháng này {m}, bạn chuyển giúp mình nhé",
    "Mừng sinh nhật {n} chúc vui vẻ",
    "Gửi tiền học phí tháng này cho con {m}",
    "Trả tiền cà phê sáng nay nha {n}",
    "Tiền thuê nhà tháng này {m}, mình gửi nhé chị",
    "Cảm ơn bạn đã mua hàng, đơn {s} sẽ giao trong 2 ngày",
    "Bạn ơi tối nay đi ăn không, mình chuyển trước tiền cọc {m}",
    "Hoàn tiền vé xem phim {m} nhé",
    "Chuyển tiền mua quà cho bé {m} cảm ơn bạn",
]


def _fill(tpl: str, r: random.Random) -> str:
    return tpl.format(m=money(r), s=stk(r), b=r.choice(BANKS), n=r.choice(NAMES))


def _vary(t: str, r: random.Random) -> str:
    x = r.random()
    if x < 0.25:
        t = strip_diacritics(t)  # gõ không dấu
    elif x < 0.30:
        t = t.upper()
    if r.random() < 0.2:
        t += r.choice([" !!", " nhé", " ạ", " 🙏", "..."])
    if r.random() < 0.1:
        t = t.lower().replace("em ", "e ").replace("bạn", "b")
    return t


def templates(kind: str) -> list[str]:
    return {"wrong": WRONG, "threat": THREAT, "normal": NORMAL}[kind]


def make(kind: str, r: random.Random, tpl_pool: list[str] | None = None) -> str:
    pool = tpl_pool if tpl_pool is not None else templates(kind)
    return _vary(_fill(r.choice(pool), r), r)


def split_templates(kind: str, test_frac: float = 0.2) -> tuple[list[str], list[str]]:
    """Giữ riêng một phần mẫu cho tập kiểm tra để giảm rò rỉ do mẫu giống nhau."""
    t = templates(kind)
    k = max(1, int(len(t) * test_frac))
    return t[:-k], t[-k:]


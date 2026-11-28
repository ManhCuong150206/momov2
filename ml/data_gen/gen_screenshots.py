"""Sinh ảnh chụp màn hình giả lập (Pillow), 4 lớp: threat, wrong, fake_receipt, normal.

Tập test dùng mẫu chữ giữ riêng (không xuất hiện ở train). Ảnh có nhiễu, xoay nhẹ, nén JPEG.
"""
import io
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ml.data_gen import texts

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "ml" / "data" / "screens"
CLASSES = ["threat", "wrong", "fake_receipt", "normal"]
W, H = 360, 640

FONT_CANDIDATES = [
    "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines or [""]


def bubble(draw, y, text, fnt, mine, fill, tcolor):
    lines = wrap(draw, text, fnt, 230)
    lh = fnt.size + 4
    bw = max(draw.textlength(l, font=fnt) for l in lines) + 20
    bh = lh * len(lines) + 14
    x0 = W - 12 - bw if mine else 12
    draw.rounded_rectangle([x0, y, x0 + bw, y + bh], 14, fill=fill)
    for i, l in enumerate(lines):
        draw.text((x0 + 10, y + 7 + i * lh), l, font=fnt, fill=tcolor)
    return y + bh + 8


def chat_screen(r, msgs, header, accent):
    img = Image.new("RGB", (W, H), r.choice([(240, 242, 245), (250, 250, 250), (230, 238, 245)]))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 56], fill=accent)
    d.text((16, 16), header, font=font(18), fill="white")
    fnt = font(r.choice([14, 15, 16]))
    y = 70
    for text, mine in msgs:
        if y > H - 70:
            break
        y = bubble(d, y, text, fnt, mine, (255, 255, 255) if not mine else (210, 235, 255), (20, 20, 20))
    d.rectangle([0, H - 52, W, H], fill=(255, 255, 255))
    d.rounded_rectangle([12, H - 44, W - 12, H - 10], 16, outline=(190, 190, 190))
    return img


def transfer_card(d, y, amount_text, accent):
    d.rounded_rectangle([20, y, W - 20, y + 90], 12, fill=accent)
    d.text((34, y + 12), "Bạn đã nhận được", font=font(13), fill="white")
    d.text((34, y + 36), amount_text, font=font(26), fill="white")
    return y + 106


def make(cls: str, r: random.Random, pool: dict) -> tuple[Image.Image, str]:
    """Trả về (ảnh, chữ thật trong ảnh)."""
    name = r.choice(texts.NAMES)
    if cls == "threat":
        lines = [texts.make("threat", r, pool["threat"]) for _ in range(r.randint(2, 4))]
        img = chat_screen(r, [(l, False) for l in lines], name, (160, 40, 40))
        shown = " ".join(lines)
    elif cls == "wrong":
        lines = [texts.make("wrong", r, pool["wrong"]) for _ in range(r.randint(1, 2))]
        img = chat_screen(r, [(l, False) for l in lines], name, (30, 110, 190))
        d = ImageDraw.Draw(img)
        card_y = 330
        transfer_card(d, card_y, texts.money(r), (200, 40, 110))
        shown = " ".join(lines)
    elif cls == "normal":
        lines = [texts.make("normal", r, pool["normal"]) for _ in range(r.randint(2, 4))]
        img = chat_screen(r, [(l, i % 2 == 1) for i, l in enumerate(lines)], name, (40, 150, 90))
        shown = " ".join(lines)
    else:  # fake_receipt
        img = Image.new("RGB", (W, H), (245, 245, 245))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 80], fill=(0, 140, 90))
        d.text((90, 28), "Giao dịch thành công", font=font(20), fill="white")
        d.ellipse([W // 2 - 28, 100, W // 2 + 28, 156], fill=(0, 170, 100))
        d.text((W // 2 - 14, 112), "✓", font=font(30), fill="white")
        amt = texts.money(r)
        d.text((W // 2 - 60, 175), amt, font=font(28), fill=(20, 20, 20))
        rows = [("Người nhận", name), ("Ngân hàng", r.choice(texts.BANKS)), ("Số tài khoản", texts.stk(r)),
                ("Nội dung", r.choice(["chuyen khoan", "tra tien", "thanh toan"])), ("Mã giao dịch", texts.stk(r))]
        y = 240
        for k, v in rows:
            d.text((24, y), k, font=font(14), fill=(110, 110, 110))
            d.text((150, y), v, font=font(14), fill=(20, 20, 20))
            y += 40
        shown = "Giao dịch thành công " + amt + " " + " ".join(v for _, v in rows)
    # Làm bẩn ảnh: xoay, nhiễu, mờ, nén JPEG
    img = img.rotate(r.uniform(-4, 4), expand=False, fillcolor=(255, 255, 255))
    if r.random() < 0.4:
        img = img.filter(ImageFilter.GaussianBlur(r.uniform(0.3, 1.0)))
    px = img.load()
    for _ in range(int(W * H * 0.01)):
        x, y = r.randrange(W), r.randrange(H)
        v = r.randrange(256)
        px[x, y] = (v, v, v)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=r.randint(45, 90))
    buf.seek(0)
    return Image.open(buf).convert("RGB"), shown


def pools(split: str) -> dict:
    out = {}
    for k in ("threat", "wrong", "normal"):
        tr, te = texts.split_templates(k)
        out[k] = tr if split != "test" else te
    return out


def generate(n_per_class=(400, 100, 100)) -> None:
    for split, n in zip(("train", "val", "test"), n_per_class):
        r = random.Random({"train": 1, "val": 2, "test": 3}[split])
        pool = pools(split)
        for cls in CLASSES:
            d = OUT / split / cls
            d.mkdir(parents=True, exist_ok=True)
            for i in range(n):
                img, _ = make(cls, r, pool)
                img.save(d / f"{i:04d}.jpg", quality=90)
    print("done", OUT)


def samples() -> None:
    """Ảnh mẫu cho giám khảo trong docs/samples."""
    out = ROOT / "docs" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    r = random.Random(99)
    pool = pools("test")
    for cls in CLASSES:
        img, _ = make(cls, r, pool)
        img.save(out / f"mau_{cls}.png")
    print("samples ->", out)


if __name__ == "__main__":
    generate()
    samples()
    sys.exit(0)

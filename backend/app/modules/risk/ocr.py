"""OCR tiếng Việt bằng Tesseract. Nếu Tesseract không có, trả kết quả rỗng để pipeline dùng phương án dự phòng."""
import shutil

from PIL import Image

MIN_CONFIDENCE = 45.0


def available() -> bool:
    return shutil.which("tesseract") is not None


def read_image(path: str) -> dict:
    """Trả về {"text", "confidence", "engine"}. confidence 0-100, hoặc 0 nếu không đọc được."""
    if not available():
        return {"text": "", "confidence": 0.0, "engine": "none"}
    import pytesseract

    img = Image.open(path).convert("L")
    # Phóng to ảnh nhỏ để OCR đọc tốt hơn
    if img.width < 900:
        scale = 900 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    try:
        data = pytesseract.image_to_data(img, lang="vie", output_type=pytesseract.Output.DICT, timeout=20)
    except (RuntimeError, pytesseract.TesseractError):
        return {"text": "", "confidence": 0.0, "engine": "tesseract-error"}
    words, confs = [], []
    for w, c in zip(data["text"], data["conf"]):
        try:
            c = float(c)
        except ValueError:
            continue
        if w.strip() and c >= 0:
            words.append(w)
            confs.append(c)
    conf = sum(confs) / len(confs) if confs else 0.0
    return {"text": " ".join(words), "confidence": conf, "engine": "tesseract"}

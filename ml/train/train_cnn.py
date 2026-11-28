"""CNN nhỏ (PyTorch, CPU) phân loại ảnh chụp màn hình thành 4 lớp."""
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

from ml.data_gen.gen_screenshots import CLASSES, OUT
from ml.train.common import DISCLAIMER, MODELS, md_table, write_report

IMG_W, IMG_H = 96, 160


class SmallCNN(nn.Module):
    def __init__(self, n_classes=4):
        super().__init__()

        def block(i, o):
            return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(), nn.MaxPool2d(2))

        self.features = nn.Sequential(block(1, 16), block(16, 32), block(32, 64), block(64, 64))
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(64 * (IMG_H // 16) * (IMG_W // 16), n_classes))

    def forward(self, x):
        return self.head(self.features(x))


def preprocess(img: Image.Image) -> np.ndarray:
    g = img.convert("L").resize((IMG_W, IMG_H))
    return (np.asarray(g, dtype=np.float32) / 255.0 - 0.5) / 0.5


def load_split(name: str):
    xs, ys = [], []
    for ci, c in enumerate(CLASSES):
        for p in sorted((OUT / name / c).glob("*.jpg")):
            xs.append(preprocess(Image.open(p)))
            ys.append(ci)
    return torch.tensor(np.stack(xs)).unsqueeze(1), torch.tensor(ys)


def accuracy(model, x, y):
    model.eval()
    with torch.no_grad():
        pred = model(x).argmax(1)
    return float((pred == y).float().mean()), pred


def main(epochs=12):
    torch.manual_seed(0)
    xtr, ytr = load_split("train")
    xva, yva = load_split("val")
    xte, yte = load_split("test")
    model = SmallCNN(len(CLASSES))
    opt = torch.optim.Adam(model.parameters(), lr=2e-3)
    loss_fn = nn.CrossEntropyLoss()
    best, best_state, log = 0.0, None, []
    for ep in range(epochs):
        model.train()
        perm = torch.randperm(len(xtr))
        for i in range(0, len(perm), 32):
            idx = perm[i:i + 32]
            xb = xtr[idx]
            shift = int(np.random.randint(-3, 4))
            xb = torch.roll(xb, shifts=shift, dims=3)  # tăng cường: dịch ngang nhẹ
            opt.zero_grad()
            loss = loss_fn(model(xb), ytr[idx])
            loss.backward()
            opt.step()
        va_acc, _ = accuracy(model, xva, yva)
        log.append((ep + 1, f"{loss.item():.3f}", f"{va_acc:.3f}"))
        if va_acc >= best:
            best, best_state = va_acc, {k: v.clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    te_acc, pred = accuracy(model, xte, yte)
    cm = np.zeros((4, 4), dtype=int)
    for t, p in zip(yte.tolist(), pred.tolist()):
        cm[t][p] += 1

    MODELS.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "classes": CLASSES, "size": [IMG_W, IMG_H]}, MODELS / "cnn.pt")

    body = "# Báo cáo CNN (phân loại ảnh chụp màn hình)\n\n" + DISCLAIMER
    body += f"\n- Kiến trúc: 4 khối Conv-BN-ReLU-MaxPool, ảnh xám {IMG_W}x{IMG_H}, {sum(p.numel() for p in model.parameters()):,} tham số.\n"
    body += f"- Dữ liệu: {len(xtr)} train / {len(xva)} val / {len(xte)} test ảnh. Tập test dùng mẫu chữ giữ riêng.\n"
    body += f"- Accuracy: val tốt nhất {best:.3f}, **test {te_acc:.3f}**\n\n"
    body += "## Ma trận nhầm lẫn (hàng = thật, cột = dự đoán)\n"
    body += md_table([[CLASSES[i]] + cm[i].tolist() for i in range(4)], ["thật \\ dự đoán"] + CLASSES)
    body += "\n## Quá trình huấn luyện\n" + md_table(log, ["Epoch", "Loss (batch cuối)", "Val acc"])
    body += "\nĐộ chính xác 100% là dấu hiệu bộ dữ liệu quá dễ: mỗi lớp có dấu hiệu thị giác riêng do bộ sinh ảnh tạo ra (màu thanh tiêu đề, thẻ nhận tiền, bố cục biên lai). Mô hình có thể đang học các dấu hiệu này thay vì nội dung. Vì vậy hệ thống không dùng nhãn CNN một mình, mà kết hợp với chữ OCR đưa qua mô hình văn bản.\n"
    body += "\nẢnh sinh bằng Pillow nên đơn giản hơn ảnh thật. Accuracy cao chưa chứng minh mô hình hoạt động tốt với ảnh chụp màn hình thật từ nhiều ứng dụng.\n"
    write_report("cnn.md", body)
    print(body)


if __name__ == "__main__":
    main()

# Giai đoạn 1: build frontend
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Giai đoạn 2: backend + frontend build
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app:/app/backend
RUN apt-get update && apt-get install -y --no-install-recommends \
      tesseract-ocr tesseract-ocr-vie fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
# PyTorch bản CPU để image nhỏ hơn
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY ml/__init__.py ml/features.py ml/
COPY ml/data_gen/__init__.py ml/data_gen/
COPY ml/data_gen/texts.py ml/data_gen/gen_screenshots.py ml/data_gen/
COPY ml/train/__init__.py ml/train/common.py ml/train/train_cnn.py ml/train/
COPY ml/models/ ml/models/
# Kiến thức cho chatbot (đã cắt đoạn, đã làm sạch). Không copy raw/ (markdown thô).
COPY ml/knowledge/corpus.jsonl ml/knowledge/corpus.jsonl
COPY config.yaml .
COPY --from=web /web/dist frontend/dist
RUN mkdir -p /app/data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
WORKDIR /app/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

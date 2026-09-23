FROM python:3.11-slim

# Tesseract for scanned-invoice OCR, Poppler so pdf2image can rasterize PDF
# pages for OCR, ffmpeg so faster-whisper/PyAV can decode arbitrary audio
# containers (not just wav).
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    poppler-utils \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

# Pre-warm the Whisper model weights into the image so the first real
# request doesn't pay the download cost.
ENV WHISPER_MODEL_SIZE=small
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('${WHISPER_MODEL_SIZE}')"

ENV DATABASE_URL=sqlite:///./data/voice_to_ledger.db
RUN mkdir -p ./data

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

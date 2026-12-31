# Sentinel test site: FastAPI server + static web UI + detectors (CPU).
#   docker compose up --build        then open http://localhost:8850
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    RF_HOME=/cache/roboflow YOLO_CONFIG_DIR=/cache/ultralytics HF_HOME=/cache/hf

# OpenCV needs these shared libraries even for headless use
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
# CPU-only torch (Docker on a Mac has no GPU); then the rest of the pinned requirements
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1 torchvision==0.29.1 \
    && pip install -r requirements.txt

COPY detection detection
COPY usecases usecases
COPY server server
COPY web web
COPY eval eval
COPY tests tests
COPY pytest.ini README.md ./

EXPOSE 8850
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8850"]

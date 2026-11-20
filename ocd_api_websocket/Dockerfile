FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY packages.txt ./
COPY ocd_lib/ ./ocd_lib/
COPY ocd_api_websocket/ ./ocd_api_websocket/

RUN pip install --upgrade pip \
    && pip install -r packages.txt -r ocd_api_websocket/requirement.txt \
    && pip install ./ocd_lib ./ocd_api_websocket

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--app-dir", "/app/ocd_api_websocket/src", "--host", "0.0.0.0", "--port", "8000"]
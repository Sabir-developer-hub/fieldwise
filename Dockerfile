# fieldwise service: docker build -t fieldwise . && docker run -p 8000:8000 --env-file .env fieldwise
FROM python:3.12-slim

# OpenCV (used by the local OCR) needs these system libraries
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[gemini,openai,claude,scans,service]"

RUN useradd --create-home fieldwise && mkdir /data && chown fieldwise /data
USER fieldwise
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["fieldwise", "serve", "--host", "0.0.0.0", "--port", "8000", "--data", "/data"]

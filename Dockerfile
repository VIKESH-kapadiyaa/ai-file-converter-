# Single-stage Dockerfile optimized for Hugging Face Spaces
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV LIBREOFFICE_PATH=/usr/bin/soffice
ENV OLLAMA_MODELS=/tmp/ollama_models

# Install system deps + Python deps in one layer to reduce build time
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice-writer-nogui \
    libreoffice-calc-nogui \
    libreoffice-impress-nogui \
    pandoc \
    curl \
    ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Install Ollama
RUN curl -fsSL https://ollama.com/install.sh | sh

WORKDIR /app

# Install Python packages
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY start.sh ./start.sh

RUN chmod +x ./start.sh && \
    mkdir -p backend/uploads backend/outputs && \
    chmod -R 777 /app

EXPOSE 7860

CMD ["/app/start.sh"]

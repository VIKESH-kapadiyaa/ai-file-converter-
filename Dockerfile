# Stage 1: Build Python dependencies in isolation
FROM python:3.10-slim AS builder

WORKDIR /install
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install/packages -r requirements.txt


# Stage 2: Final lean runtime image
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV LIBREOFFICE_PATH=/usr/bin/soffice
ENV OLLAMA_MODELS=/tmp/ollama_models

# Install dependencies, LibreOffice, Pandoc, and Curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice-writer-nogui \
    libreoffice-calc-nogui \
    libreoffice-impress-nogui \
    pandoc \
    curl \
    ca-certificates \
    && apt-get autoremove -y \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

# Install Ollama inside the container
RUN curl -fsSL https://ollama.com/install.sh | sh

# Copy Python packages
COPY --from=builder /install/packages /usr/local

WORKDIR /app

# Copy application source code
COPY backend/ ./backend/
COPY frontend/ ./frontend/

# Copy startup script and make it executable
COPY start.sh ./start.sh
RUN chmod +x ./start.sh

# Ensure the /app directory permissions are writable by user 1000 (Hugging Face user)
RUN mkdir -p backend/uploads backend/outputs && \
    chmod -R 777 /app

# Hugging Face default port
EXPOSE 7860

# Run the startup script
CMD ["/app/start.sh"]

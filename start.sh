#!/bin/bash

# Set custom directory for Ollama models so it is writable by user 1000 on Hugging Face
export OLLAMA_MODELS=/tmp/ollama_models
mkdir -p $OLLAMA_MODELS

# Install Ollama at runtime (not during Docker build to keep image small)
echo "Installing Ollama..."
curl -fsSL https://ollama.com/install.sh | sh

# Start Ollama in the background
echo "Starting Ollama server..."
ollama serve &

# Wait for Ollama server to boot up
echo "Waiting for Ollama to boot up..."
until curl -s http://127.0.0.1:11434/api/tags > /dev/null; do
    sleep 1
done

# Pull TinyLlama model
echo "Pulling TinyLlama model..."
ollama pull tinyllama

# Navigate to backend and start the FastAPI application on port 7860
echo "Starting FastAPI backend..."
cd /app/backend
uvicorn main:app --host 0.0.0.0 --port 7860 --workers 2

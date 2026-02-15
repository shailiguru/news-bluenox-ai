FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install deps
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the backend code (as a package)
COPY backend/ ./backend/

# Create persistent data directory for SQLite
RUN mkdir -p /app/data

EXPOSE 8001

# Railway injects PORT env var; default to 8001 for local
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8001}

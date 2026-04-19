# syntax=docker/dockerfile:1

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System dependencies for scientific stack
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

# Copy application code and model/data assets needed by the backend
COPY backend/app /app/backend/app
COPY src /app/src
COPY models /app/models
COPY data /app/data

# Ensure imports like `from src...` are resolvable
ENV PYTHONPATH=/app

# Persist database under /data (mountable volume)
ENV PROJECT_ALPHA_DB_PATH=/data/project_alpha_api.db
RUN mkdir -p /data

EXPOSE 8000

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ==============================================================================
# 🐳 Dockerfile for AI Buddy / Dark Gravity FastAPI Multi-Agent Backend
# ==============================================================================
FROM python:3.12-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend source code & assets
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini .
COPY skills/ ./skills/
COPY index.html .
COPY langgraph.json .

# Create directories for persistent storage and logs
RUN mkdir -p /app/data /app/logs

# Expose API and WebSocket port
EXPOSE 8000

# Container healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/ || exit 1

# Start FastAPI application with Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

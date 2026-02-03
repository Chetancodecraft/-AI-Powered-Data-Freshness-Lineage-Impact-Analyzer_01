#!/bin/bash
# Production startup script for SLA Control Plane API

set -e  # Exit on error

echo "🚀 Starting SLA Control Plane API..."

# Activate virtual environment
if [ -d ".venv" ]; then
    source .venv/bin/activate
else
    echo "❌ Virtual environment not found. Run: python -m venv .venv && .venv/bin/pip install -r requirements.txt"
    exit 1
fi

# Validate environment variables
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found. Using environment variables from shell."
fi

# Database initialization (idempotent)
if [ "${INIT_DB:-false}" == "true" ]; then
    echo "📦 Initializing database schema..."
    python setup_db.py
fi

# Start server
echo "✅ Starting Uvicorn server on port ${PORT:-8000}..."
exec uvicorn app.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WORKERS:-1}" \
    --log-level info

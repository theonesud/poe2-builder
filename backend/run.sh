#!/bin/bash

# Exit on error
set -e

# Ensure we're in the backend directory
if [ ! -f "main.py" ]; then
    echo "❌ Error: run.sh must be executed from the backend directory."
    exit 1
fi

# Export PYTHONPATH so imports work correctly
export PYTHONPATH=$PYTHONPATH:$(pwd)

# Check for virtual environment and sync if needed
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment and installing dependencies..."
    uv sync
fi

# Run the FastAPI server
if [ -f ".venv/bin/uvicorn" ]; then
    echo "🚀 Starting POE2 Builder Backend on http://0.0.0.0:8000 (via .venv)"
    .venv/bin/uvicorn main:app --reload --reload-include .env --reload-exclude .venv --host 0.0.0.0 --port 8000 --no-access-log
else
    echo "🚀 Starting POE2 Builder Backend on http://0.0.0.0:8000 (via uv run)"
    uv run uvicorn main:app --reload --reload-include .env --reload-exclude .venv --host 0.0.0.0 --port 8000 --no-access-log
fi

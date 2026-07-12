#!/bin/bash
set -e

echo "🎨 Formatting backend with ruff..."
uv run ruff format .

echo "🔍 Linting and autofixing backend with ruff..."
uv run ruff check --fix --unsafe-fixes .

echo "✅ Backend formatting and linting complete!"

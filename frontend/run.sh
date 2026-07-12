#!/bin/bash

# Exit on error
set -e

# Ensure we're in the frontend directory
if [ ! -f "package.json" ]; then
    echo "❌ Error: run.sh must be executed from the frontend directory."
    exit 1
fi

lsof -ti:3000 | xargs kill -9 2>/dev/null || true

rm -rf node_modules
rm -rf .next
rm -rf .package-lock.json
rm -rf bun.lock

# Install dependencies if needed
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies with bun..."
    bun install
fi

echo "🚀 Starting POE2 Builder Frontend (next dev)"
bun run dev

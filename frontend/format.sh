#!/bin/bash
set -e

echo "🎨 Formatting frontend with biome..."
npx @biomejs/biome format --write app components lib types middleware.ts

echo "🔍 Linting and autofixing frontend with biome..."
npx @biomejs/biome check --write --unsafe app components lib types middleware.ts

echo "✅ Frontend formatting and linting complete!"

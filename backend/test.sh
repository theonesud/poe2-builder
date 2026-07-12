#!/bin/bash

# Ensure we're in the backend directory
if [ ! -d "tests" ]; then
    echo "❌ Error: test.sh must be executed from the backend directory."
    exit 1
fi

# Export PYTHONPATH so imports work correctly
export PYTHONPATH=$PYTHONPATH:$(pwd)

# Determine the pytest command
if [ -f ".venv/bin/pytest" ]; then
    PYTEST_CMD=".venv/bin/pytest -s -v --disable-warnings"
else
    PYTEST_CMD="uv run pytest -s -v --disable-warnings"
fi

# Default values
COVERAGE=false
PYTEST_ARGS=""

# Parse arguments
while [[ "$#" -gt 0 ]]; do
    case $1 in
        --cov) COVERAGE=true ;;
        *) PYTEST_ARGS+="$1 " ;;
    esac
    shift
done

if [ "$COVERAGE" = true ]; then
    echo "📊 Running tests with coverage report..."
    $PYTEST_CMD --cov=. --cov-report=term-missing $PYTEST_ARGS
else
    echo "🧪 Running tests..."
    $PYTEST_CMD $PYTEST_ARGS
fi

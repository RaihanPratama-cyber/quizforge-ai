#!/bin/bash
# Start QuizForge AI:  ./run.sh [port]   (default port 8000)
set -e
cd "$(dirname "$0")"
python3 app.py "${1:-8000}"

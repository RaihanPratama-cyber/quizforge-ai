#!/bin/bash
# Run the full QuizForge AI test suite (unit tests + live server tests).
# Usage: ./run_tests.sh
set -e
cd "$(dirname "$0")"
python3 app.py 8123 >/tmp/quizforge_test_server.log 2>&1 &
SERVER_PID=$!
trap "kill $SERVER_PID 2>/dev/null || true" EXIT
# Wait for the server to answer.
for i in $(seq 1 20); do
  if curl -sf http://127.0.0.1:8123/api/health >/dev/null 2>&1; then break; fi
  sleep 0.5
done
python3 -m unittest test_quizforge -v
echo "ALL TESTS DONE (server pid $SERVER_PID stopped by trap)"

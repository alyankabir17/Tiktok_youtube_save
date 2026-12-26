#!/bin/bash
# Starts the backend and the frontend together. Ctrl+C stops both.
set -e
cd "$(dirname "$0")"

if [ ! -x backend/venv/bin/python ] || [ ! -d node_modules ] || [ ! -f backend/.env ]; then
    echo "Not set up yet. Follow \"Set up\" in README.md first."
    exit 1
fi

trap 'kill $(jobs -p) 2>/dev/null' EXIT

(cd backend && exec venv/bin/python -m uvicorn app.main:app --reload) &
(cd frontend && exec ../node_modules/.bin/vite) &

echo "VideoSave: http://localhost:3001   API docs: http://localhost:8000/docs"
wait -n # if one of them stops, stop the other too

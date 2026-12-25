#!/usr/bin/env bash
# Start Guruvu on http://127.0.0.1:8000
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env - put your Sarvam API key in it, then run this again."
  exit 1
fi

exec uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

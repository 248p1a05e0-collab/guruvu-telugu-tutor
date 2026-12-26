#!/usr/bin/env bash
# Start Guruvu on http://127.0.0.1:8000
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate
pip install --quiet -r requirements.txt

mock_mode="${SARVAM_MOCK:-0}"
mock_mode="${mock_mode,,}"
if [ ! -f .env ] && [ -z "${SARVAM_API_KEY:-}" ] && [[ ! "$mock_mode" =~ ^(1|true|yes|on)$ ]]; then
  cp .env.example .env
  echo "Created .env. Add a Sarvam key for live mode, or run SARVAM_MOCK=1 ./run.sh for the offline demo."
  exit 1
fi

exec uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

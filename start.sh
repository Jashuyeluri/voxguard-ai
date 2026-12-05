#!/bin/sh
set -eu
case "${SERVICE_MODE:-api}" in
  api) exec uvicorn voxguard.api:app --host 0.0.0.0 --port "${PORT:-8000}" ;;
  dashboard) exec streamlit run dashboard.py --server.address=0.0.0.0 --server.port "${PORT:-8501}" ;;
  *) echo "Unknown SERVICE_MODE: ${SERVICE_MODE}" >&2; exit 2 ;;
esac

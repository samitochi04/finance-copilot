#!/usr/bin/env bash
# Post deploy smoke check. Confirms the stack is up and reports whether the
# OpenAI key and SMTP credentials were actually picked up, which is the thing
# most likely to be silently wrong on a fresh machine.
#
# Usage: ./scripts/verify.sh [base_url]        default: http://localhost:8000

set -uo pipefail
BASE="${1:-http://localhost:8000}"

green() { printf "\033[0;32m%s\033[0m\n" "$1"; }
red()   { printf "\033[0;31m%s\033[0m\n" "$1"; }
warn()  { printf "\033[0;33m%s\033[0m\n" "$1"; }

echo "Checking $BASE ..."
HEALTH="$(curl -fsS --max-time 10 "$BASE/health" 2>/dev/null)" || {
  red "FAIL: no response from $BASE/health"
  echo "  Is the stack running?  docker compose ps"
  echo "  Backend logs:          docker compose logs backend"
  exit 1
}
green "OK: backend is up"

AI_MODE="$(printf '%s' "$HEALTH" | python3 -c "import json,sys;print(json.load(sys.stdin)['ai_mode'])")"
EMAIL_MODE="$(printf '%s' "$HEALTH" | python3 -c "import json,sys;print(json.load(sys.stdin)['email_mode'])")"
RESOLVED="$(printf '%s' "$HEALTH" | python3 -c "import json,sys;print(json.load(sys.stdin)['models_resolved'])")"
MODELS="$(printf '%s' "$HEALTH" | python3 -c "import json,sys;d=json.load(sys.stdin)['models'];print(f\"{d['reasoning']} | {d['code']} | {d['realtime']}\")")"
LAST_ERR="$(printf '%s' "$HEALTH" | python3 -c "import json,sys;print(json.load(sys.stdin).get('last_ai_error') or '')")"

if [ "$AI_MODE" = "live" ]; then
  green "OK: AI mode is live"
  if [ "$RESOLVED" = "True" ]; then
    green "OK: models resolved -> $MODELS"
  else
    warn "WARN: could not list models. The key may be invalid or network blocked."
    warn "      Falling back to configured names: $MODELS"
  fi
else
  warn "WARN: AI mode is demo. Set OPENAI_API_KEY in .env and restart."
fi

if [ "$EMAIL_MODE" = "smtp" ]; then
  green "OK: SMTP configured. Codes will be emailed."
else
  warn "WARN: SMTP not configured. Codes print to: docker compose logs backend"
fi

[ -n "$LAST_ERR" ] && warn "WARN: last AI error -> $LAST_ERR"

echo
echo "Health payload:"
printf '%s' "$HEALTH" | python3 -m json.tool
echo
green "Done. Open the app and sign in."

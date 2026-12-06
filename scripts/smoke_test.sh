#!/usr/bin/env bash
# =============================================================================
# Identity Guard — end-to-end smoke test
#
# Runs against a live service:
#   1) /health (no auth)
#   2) /v1/encrypt  with a PII sample
#   3) /v1/decrypt  of the encrypted output
#   4) asserts the round-trip text equals the original
#   5) negative tests: 401 (no key / bad key), 400 (double-encrypt)
#
# Usage:
#   scripts/smoke_test.sh [BASE_URL] [API_KEY]
# Defaults: http://localhost:8844  and  the API_KEY from ./../.env
# =============================================================================
set -euo pipefail

BASE_URL="${1:-http://localhost:8844}"
API_KEY="${2:-}"

# fall back to the .env in the project root
if [[ -z "$API_KEY" && -f .env ]]; then
  API_KEY="$(grep -E '^API_KEY=' .env | cut -d= -f2- | head -n1 | cut -d, -f1 | tr -d '[:space:]')"
fi
# also try the project-root .env when run from scripts/
if [[ -z "$API_KEY" && -f ../.env ]]; then
  API_KEY="$(grep -E '^API_KEY=' ../.env | cut -d= -f2- | head -n1 | cut -d, -f1 | tr -d '[:space:]')"
fi
if [[ -z "$API_KEY" ]]; then
  echo "FAIL: no API key found (pass as \$2 or set .env API_KEY)" >&2
  exit 1
fi

PASS=0; FAIL=0
ok()   { echo "  PASS: $1"; PASS=$((PASS+1)); }
bad()  { echo "  FAIL: $1"; FAIL=$((FAIL+1)); }

echo "=== Identity Guard smoke test against $BASE_URL ==="

# 1) health -----------------------------------------------------------------
code=$(curl -s -o /tmp/ig_smoke_health.json -w '%{http_code}' "$BASE_URL/health")
if [[ "$code" == "200" ]] && grep -q '"status":"ok"' /tmp/ig_smoke_health.json; then
  ok "GET /health -> 200 ok"
else
  bad "GET /health -> $code ($(cat /tmp/ig_smoke_health.json 2>/dev/null))"
fi

# 2) encrypt ----------------------------------------------------------------
ORIG_TEXT='My name is John Smith and my phone is 1-404-468-0678. My SSN is 257-01-9529.'
ENC_JSON=$(curl -s -X POST "$BASE_URL/v1/encrypt" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -d "$(python3 -c 'import json,sys; print(json.dumps({"text": sys.argv[1]}))' "$ORIG_TEXT")")
echo "  encrypt -> $ENC_JSON"

if echo "$ENC_JSON" | grep -qE -- '[A-Za-z0-9_-]{32,}-pii'; then
  ok "encrypt returned PII tokens"
  ENC_TEXT=$(echo "$ENC_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["text"])')
else
  bad "encrypt did not return PII tokens"
  ENC_TEXT="$ORIG_TEXT"
fi

# 3) decrypt ----------------------------------------------------------------
DEC_JSON=$(curl -s -X POST "$BASE_URL/v1/decrypt" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -d "$(python3 -c 'import json,sys; print(json.dumps({"text": sys.argv[1]}))' "$ENC_TEXT")")
echo "  decrypt -> $DEC_JSON"

FAILED_COUNT=$(echo "$DEC_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("failed_count",0))')
DEC_TEXT=$(echo "$DEC_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["text"])')

if [[ "$FAILED_COUNT" == "0" ]] && [[ "$DEC_TEXT" == "$ORIG_TEXT" ]]; then
  ok "round-trip: decrypted text == original"
else
  bad "round-trip mismatch (failed_count=$FAILED_COUNT)"
  echo "    expected: $ORIG_TEXT"
  echo "    got:      $DEC_TEXT"
fi

# 4) negative: 401 with no key ----------------------------------------------
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE_URL/v1/encrypt" \
  -H 'Content-Type: application/json' -d '{"text":"hello"}')
[[ "$code" == "401" ]] && ok "no API key -> 401" || bad "no API key -> $code (expected 401)"

# 5) negative: 401 with a bad key -------------------------------------------
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE_URL/v1/encrypt" \
  -H 'Content-Type: application/json' -H 'X-API-Key: definitely-wrong-key' \
  -d '{"text":"hello"}')
[[ "$code" == "401" ]] && ok "bad API key -> 401" || bad "bad API key -> $code (expected 401)"

# 6) negative: 400 double-encrypt -------------------------------------------
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE_URL/v1/encrypt" \
  -H 'Content-Type: application/json' -H "X-API-Key: $API_KEY" \
  -d "$(python3 -c 'import json,sys; print(json.dumps({"text": sys.argv[1]}))' "$ENC_TEXT")")
[[ "$code" == "400" ]] && ok "encrypt of tokenized text -> 400" || bad "double-encrypt -> $code (expected 400)"

echo
echo "=== Result: $PASS passed, $FAIL failed ==="
exit $((FAIL > 0 ? 1 : 0))

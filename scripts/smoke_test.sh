#!/usr/bin/env bash
# Smoke test: usage  smoke_test.sh <base_url> <expected_version>
# Exits non-zero on the first failed check. Used by Jenkins after SIT deploy.
set -euo pipefail

BASE_URL="${1:?base url required}"
EXPECTED_VERSION="${2:?expected version required}"
RETRIES="${RETRIES:-30}"
SLEEP="${SLEEP:-5}"

echo "[smoke] target=${BASE_URL} expected_version=${EXPECTED_VERSION}"

# 1. Wait until the NEW version is the one serving traffic.
for i in $(seq 1 "$RETRIES"); do
  body="$(curl -fsS --max-time 5 "${BASE_URL}/" 2>/dev/null || true)"
  if echo "$body" | grep -q "\"version\":\"${EXPECTED_VERSION}\""; then
    echo "[smoke] version ${EXPECTED_VERSION} is live (attempt ${i})"
    break
  fi
  if [ "$i" -eq "$RETRIES" ]; then
    echo "[smoke] FAIL: version ${EXPECTED_VERSION} never became live. Last body: ${body}"
    exit 1
  fi
  sleep "$SLEEP"
done

# 2. Health + readiness
curl -fsS --max-time 5 "${BASE_URL}/healthz" >/dev/null && echo "[smoke] /healthz OK"
curl -fsS --max-time 5 "${BASE_URL}/readyz"  >/dev/null && echo "[smoke] /readyz OK"

# 3. Functional API check
result="$(curl -fsS --max-time 5 "${BASE_URL}/api/add/2/3")"
echo "$result" | grep -q '"result":5' && echo "[smoke] /api/add OK" || { echo "[smoke] FAIL: api/add returned ${result}"; exit 1; }

echo "[smoke] PASSED"

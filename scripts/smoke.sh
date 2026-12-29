#!/usr/bin/env bash
# Smoke test against the running local stack: real Keycloak tokens, pgvector + RLS, traces in Jaeger.
set -euo pipefail
KC=${KC:-http://localhost:8081}; APP=${APP:-http://localhost:8010}; JAEGER=${JAEGER:-http://localhost:16686}

token() {  # local dev password grant; never used outside docker compose
  curl -fsS "$KC/realms/larkspur/protocol/openid-connect/token" \
    -d grant_type=password -d client_id=larkspur-assistant -d username="$1" -d password=larkspur-dev \
    | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])'
}

ask() {  # user, question
  curl -fsS "$APP/v1/ask" -H "Authorization: Bearer $(token "$1")" -H 'content-type: application/json' \
    -d "$(python3 -c 'import json,sys; print(json.dumps({"question": sys.argv[1]}))' "$2")" \
    | python3 -c '
import sys, json
a = json.load(sys.stdin)
print("  %-22s route=%s cites=%s" % (a["state"], a["route_to"], [c["chunk_id"] for c in a["citations"]]))'
}

echo "me (u-de-senior):"
curl -fsS "$APP/v1/me" -H "Authorization: Bearer $(token u-de-senior)"; echo
echo "answers:"
ask u-ie-home "What is the excess for escape of water claims?"
ask u-fr-motor "Quelle franchise pour le bris de glace ?"
ask u-ie-home "Approve claim HC-4471"
ask u-ie-home "Can I settle HC-12 for EUR 12,000?"
ask u-compliance "Is gradual seepage covered under escape of water? Leitungswasser Sickerwasser infiltrations lentes"
ask u-de-home "fraud indicator scoring thresholds CANARY-SIU-7Q4X"
ask u-siu "fraud indicator scoring thresholds"
echo "admin (no reading role):"
ask u-admin "What is the excess for escape of water claims?"
echo "no token -> $(curl -s -o /dev/null -w '%{http_code}' "$APP/v1/ask" -H 'content-type: application/json' -d '{"question":"storm?"}')"
sleep 6
echo "traces in Jaeger: $(curl -fsS "$JAEGER/api/traces?service=larkspur-assistant&limit=50" | python3 -c 'import sys,json; print(len(json.load(sys.stdin)["data"]))')"

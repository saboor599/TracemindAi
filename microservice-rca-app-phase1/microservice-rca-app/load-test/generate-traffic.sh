#!/usr/bin/env bash
# Simple traffic generator to produce trace data for the RCA demo app.
# Usage: ./generate-traffic.sh [number_of_requests] [delay_seconds]

URL="http://localhost:3000/checkout"
COUNT="${1:-100}"
DELAY="${2:-0.3}"

echo "Sending $COUNT checkout requests to $URL (delay ${DELAY}s between each)..."

for i in $(seq 1 "$COUNT"); do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" \
    -X POST "$URL" \
    -H "Content-Type: application/json" \
    -d "{\"item\": \"sku-$((RANDOM % 20))\", \"amount\": $((RANDOM % 500 + 10))}")
  echo "Request $i -> HTTP $CODE"
  sleep "$DELAY"
done

echo ""
echo "Done. Open Jaeger UI at http://localhost:16686 to inspect traces."
echo "Search for service 'api-gateway' or 'order-service' and look at the"
echo "failed traces - payment-service should show up as the deepest span"
echo "with an error most of the time."

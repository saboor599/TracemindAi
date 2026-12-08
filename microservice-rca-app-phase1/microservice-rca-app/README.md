# AI-Based Root Cause Analysis for Distributed Microservices — Phase 1

**Phase 1 scope:** dummy microservices + Docker + OpenTelemetry + Jaeger.
No ML, no Kafka, no frontend yet — this phase's only job is to produce
realistic, imperfect execution traces for everything else to be built on.

## What's in here

Five tiny services that form one call chain, deliberately mixing Node.js
and Python so you get practice in both:

```
client
  -> api-gateway        (Node/Express, port 3000)
       -> order-service (Python/FastAPI, port 8001)
            -> inventory-service   (Node/Express, port 3002)
            -> payment-service     (Python/FastAPI, port 8003)  <- flaky by design
            -> notification-service (Node/Express, port 3004)   <- soft dependency
```

Every service is instrumented with the OpenTelemetry SDK (auto-instrumentation
for HTTP/Express/FastAPI/httpx) and exports spans over OTLP/HTTP to an
`otel-collector`, which forwards them to `jaeger`.

`payment-service` has a much higher `FAILURE_RATE` and higher latency range
than the others (set in `docker-compose.yml`). That's intentional: it's your
"true root cause" for the demo. When checkout fails, you'll see errors
surface in `api-gateway` and `order-service` too — but the trace's actual
origin is always `payment-service`. That's exactly the pattern the ML engine
(Phase 3) will need to learn to trace backward through the span tree instead
of just flagging whichever service the user-facing error came from.

## Prerequisites

- Docker + Docker Compose (Docker Desktop is fine)
- ~4GB free RAM is enough for this phase specifically (Jaeger + collector +
  5 tiny services). Later phases that add Kafka, Spark, Elasticsearch, and
  Kubernetes will need considerably more — 16GB+ recommended — so don't
  worry about that yet.

## Run it

```bash
cd microservice-rca-app
docker compose up --build
```

Wait for all containers to report ready, then:

- Jaeger UI: http://localhost:16686
- API Gateway: http://localhost:3000/checkout

Generate some traffic (mix of successes and failures) so you have traces to
look at:

```bash
chmod +x load-test/generate-traffic.sh
./load-test/generate-traffic.sh 150 0.3
```

Or a single manual request:

```bash
curl -X POST http://localhost:3000/checkout \
  -H "Content-Type: application/json" \
  -d '{"item": "sku-7", "amount": 42}'
```

## Explore in Jaeger

1. Open http://localhost:16686
2. Select **Service: api-gateway** → **Find Traces**
3. Click into a trace with an error (red) — you'll see the full call tree:
   `api-gateway → order-service → payment-service`, with the failing span
   deep in the tree, not at the top.

This is the raw material Phase 3's algorithm will consume: parent/child
span relationships, timing, and error status per span.

## Tuning the failure scenario

Edit the `FAILURE_RATE`, `MIN_LATENCY_MS`, `MAX_LATENCY_MS` environment
variables per service in `docker-compose.yml` and re-run `docker compose up
--build` to change the demo's "personality" — e.g. make `inventory-service`
the root cause instead, or simulate two services degrading at once.

## Roadmap (next phases)

- **Phase 2 — Data pipeline:** Kafka ingesting spans out of Jaeger/the
  collector, Spark (or a simpler consumer to start) for feature extraction,
  Elasticsearch for indexed trace storage.
- **Phase 3 — ML engine:** Isolation Forest for anomaly detection +
  LSTM for temporal deviation detection, plus graph traversal over the
  span tree to walk backward from symptoms to root cause.
- **Phase 4 — Frontend:** React dashboard for trace visualization and
  root-cause reports.
- **Phase 5 — Kubernetes:** manifests to run the whole stack on `kind`/
  `minikube` locally, matching the PDF's target architecture.

We'll build these one at a time so each phase is testable against real
data from the last.

import asyncio
import os
import random

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry import trace

from tracing import setup_tracing

app = FastAPI()
setup_tracing(app, os.getenv("SERVICE_NAME", "payment-service"))

FAILURE_RATE = float(os.getenv("FAILURE_RATE", "0.1"))
MIN_LATENCY_MS = int(os.getenv("MIN_LATENCY_MS", "20"))
MAX_LATENCY_MS = int(os.getenv("MAX_LATENCY_MS", "200"))

tracer = trace.get_tracer(__name__)


@app.post("/charge")
async def charge(request: Request):
    body = await request.json()
    latency_s = random.uniform(MIN_LATENCY_MS, MAX_LATENCY_MS) / 1000.0
    await asyncio.sleep(latency_s)

    span = trace.get_current_span()
    span.set_attribute("payment.simulated_latency_ms", latency_s * 1000)

    if random.random() < FAILURE_RATE:
        span.set_attribute("payment.failure_injected", True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "payment_gateway_timeout",
                "detail": "downstream payment processor did not respond in time",
            },
        )

    return {"status": "charged", "amount": body.get("amount", 0)}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "payment-service"}

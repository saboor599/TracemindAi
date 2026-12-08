import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from tracing import setup_tracing

app = FastAPI()
setup_tracing(app, os.getenv("SERVICE_NAME", "order-service"))

INVENTORY_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:3002")
PAYMENT_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8003")
NOTIFICATION_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:3004")


@app.post("/orders")
async def create_order(request: Request):
    body = await request.json()

    async with httpx.AsyncClient(timeout=5.0) as client:
        # 1. Check inventory - a hard dependency
        try:
            inv_resp = await client.post(f"{INVENTORY_URL}/check", json=body)
            inv_resp.raise_for_status()
        except httpx.HTTPError as e:
            return JSONResponse(
                status_code=502,
                content={"error": "inventory_unavailable", "detail": str(e)},
            )

        # 2. Charge payment - a hard dependency, and the demo's intentional
        #    weak link (see payment-service's FAILURE_RATE in docker-compose.yml)
        try:
            pay_resp = await client.post(f"{PAYMENT_URL}/charge", json=body)
            pay_resp.raise_for_status()
        except httpx.HTTPError as e:
            return JSONResponse(
                status_code=502,
                content={"error": "payment_failed", "detail": str(e)},
            )

        # 3. Notify - a soft dependency, failures here don't fail the order
        #    but are still captured as their own span for the trace graph.
        try:
            await client.post(f"{NOTIFICATION_URL}/notify", json=body)
        except httpx.HTTPError:
            pass

    return {"status": "order_placed", "item": body.get("item", "unknown")}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "order-service"}

from fastapi import FastAPI, Header, HTTPException, Body, status
from packages.core.database import init_db
from packages.api import orders, riders, support
from services.tracking import sse
import os
import hmac
import hashlib
import json
from typing import Optional

app = FastAPI(title="Tomato Live Backend", version="1.0.0")

# Initialize DB tables (Wrapped in try/except for serverless cold starts)
try:
    init_db()
except Exception as e:
    print(f"Skipping init_db on startup: {e}")

# Include routers
app.include_router(orders.router, prefix="/api")
app.include_router(riders.router, prefix="/api")
app.include_router(sse.router, prefix="/api")
app.include_router(support.router, prefix="/api")

# --- Test Hooks & Webhooks ---
ENABLE_EVAL_ACTORS = os.getenv("ENABLE_EVAL_ACTORS", "true").lower() == "true"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "whsec_aiopen_r2_test")

@app.post("/api/eval/actors", status_code=status.HTTP_200_OK)
def eval_actors(payload: dict):
    if not ENABLE_EVAL_ACTORS:
        raise HTTPException(status_code=403, detail="Disabled")

    num_riders = payload.get("riders", 1)
    num_restaurants = payload.get("restaurants", 1)
    num_customers = payload.get("customers", 1)

    return {
        "riders": [{"id": f"rider_{i}", "token": f"token_r_{i}", "capacity": payload.get("rider_capacity", 2)} for i in range(num_riders)],
        "restaurants": [{"id": f"rest_{i}", "token": f"token_rest_{i}"} for i in range(num_restaurants)],
        "customers": [{"id": f"cust_{i}", "token": f"token_cust_{i}"} for i in range(num_customers)]
    }

@app.post("/api/payments/webhook")
async def payment_webhook(payload: dict = Body(...), x_signature: Optional[str] = Header(None, alias="X-Signature")):
    if not x_signature:
        raise HTTPException(status_code=400, detail="Missing X-Signature")

    try:
        parts = dict(item.split("=") for item in x_signature.split(","))
        timestamp = parts.get("t")
        sig_hash = parts.get("v1")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid X-Signature format")

    if not timestamp or not sig_hash:
        raise HTTPException(status_code=400, detail="Missing timestamp or signature")

    raw_body = json.dumps(payload, separators=(',', ':')).encode('utf-8')
    message = f"{timestamp}.{raw_body.decode('utf-8')}".encode('utf-8')
    expected_sig = hmac.new(WEBHOOK_SECRET.encode('utf-8'), message, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected_sig, sig_hash):
        raise HTTPException(status_code=401, detail="Invalid signature")

    event_type = payload.get("type")
    data = payload.get("data", {})
    order_id = data.get("order_id")

    if event_type == "payment.succeeded" and order_id:
        from packages.core.database import SessionLocal, OrderModel, OrderStatus
        db = SessionLocal()
        try:
            order = db.query(OrderModel).filter(OrderModel.id == order_id).first()
            if order and order.status == OrderStatus.PLACED:
                order.status = OrderStatus.PAID
                db.commit()
        finally:
            db.close()

    return {"status": "success", "order_id": order_id}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

from mangum import Mangum
handler = Mangum(app)

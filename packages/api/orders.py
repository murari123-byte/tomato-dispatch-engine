from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
import uuid
import time
from collections import defaultdict

from packages.core.database import SessionLocal, OrderModel, OrderStatus
from services.dispatch.state_machine import can_transition
from services.dispatch.worker import dispatch_order

router = APIRouter()

# In-memory rate limiting store (IP/Client -> timestamp list)
RATE_LIMIT_WINDOW = 60 # seconds
RATE_LIMIT_MAX_REQUESTS = 100
request_counts = defaultdict(list)

def check_rate_limit(client_id: str = "default_client"):
    now = time.time()
    timestamps = request_counts[client_id]
    # Filter timestamps within window
    timestamps = [t for t in timestamps if now - t < RATE_LIMIT_WINDOW]
    if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Too many requests.")
    timestamps.append(now)
    request_counts[client_id] = timestamps

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class OrderCreate(BaseModel):
    customer_id: str
    restaurant_id: str
    total: float
    batch_preference: Optional[bool] = False  # Bonus feature flag for order batching

@router.post("/orders")
def create_order(
    order: OrderCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db)
):
    check_rate_limit()

    # Idempotent check
    existing = db.query(OrderModel).filter(OrderModel.idempotency_key == idempotency_key).first()
    if existing:
        return existing

    new_order = OrderModel(
        id=str(uuid.uuid4()),
        customer_id=order.customer_id,
        restaurant_id=order.restaurant_id,
        total=order.total,
        idempotency_key=idempotency_key,
        status=OrderStatus.PLACED
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order)
    return new_order

@router.post("/orders/{id}/status")
def update_order_status(id: str, new_status: OrderStatus, db: Session = Depends(get_db)):
    check_rate_limit()

    order = db.query(OrderModel).filter(OrderModel.id == id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if not can_transition(order.status, new_status):
        raise HTTPException(status_code=400, detail=f"Illegal transition from {order.status} to {new_status}")

    order.status = new_status
    db.commit()

    if new_status == OrderStatus.READY:
        import asyncio
        asyncio.create_task(dispatch_order(order.id))

    db.refresh(order)
    return order

@router.get("/orders/{id}")
def get_order(id: str, db: Session = Depends(get_db)):
    order = db.query(OrderModel).filter(OrderModel.id == id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

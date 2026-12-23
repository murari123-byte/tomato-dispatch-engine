from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import asyncio
import json

from packages.core.database import SessionLocal, OrderModel, RiderLocationModel

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/orders/{id}/track")
async def track_order(id: str):
    """
    Server-Sent Events (SSE) endpoint for live order tracking.
    Streams order status, assigned rider, and their current location every 3 seconds.
    """
    async def event_generator():
        db = SessionLocal()
        try:
            while True:
                order = db.query(OrderModel).filter(OrderModel.id == id).first()
                if not order:
                    yield f"data: {json.dumps({'error': 'Order not found'})}\n\n"
                    break

                rider_loc = None
                if order.assigned_rider_id:
                    rider_loc = db.query(RiderLocationModel).filter(
                        RiderLocationModel.rider_id == order.assigned_rider_id
                    ).first()

                data = {
                    "order_id": order.id,
                    "status": order.status,
                    "assigned_rider_id": order.assigned_rider_id,
                    "rider_location": {
                        "lat": rider_loc.lat if rider_loc else None,
                        "lng": rider_loc.lng if rider_loc else None,
                        "updated_at": str(rider_loc.updated_at) if rider_loc else None
                    } if rider_loc else None,
                    "eta_minutes": 15 # Placeholder ETA calculation
                }

                yield f"data: {json.dumps(data)}\n\n"

                # If delivered or cancelled, stop tracking
                if order.status in ["DELIVERED", "CANCELLED"]:
                    break

                await asyncio.sleep(3)
        finally:
            db.close()

    return StreamingResponse(event_generator(), media_type="text/event-stream")

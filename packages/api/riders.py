from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from packages.core.database import SessionLocal, RiderLocationModel, OrderModel, OrderStatus
from datetime import datetime

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class LocationUpdate(BaseModel):
    lat: float
    lng: float

@router.post("/riders/{id}/location")
def update_rider_location(id: str, loc: LocationUpdate, db: Session = Depends(get_db)):
    rider = db.query(RiderLocationModel).filter(RiderLocationModel.rider_id == id).first()

    if rider:
        rider.lat = loc.lat
        rider.lng = loc.lng
        rider.updated_at = datetime.utcnow()
    else:
        rider = RiderLocationModel(rider_id=id, lat=loc.lat, lng=loc.lng)
        db.add(rider)

    db.commit()
    return {"status": "updated"}

@router.get("/riders/{id}/offers")
def get_rider_offers(id: str, db: Session = Depends(get_db)):
    # Bonus: Support batching up to 2 orders per rider route
    orders = db.query(OrderModel).filter(
        OrderModel.assigned_rider_id == id,
        OrderModel.status.in_([OrderStatus.ACCEPTED, OrderStatus.READY])
    ).limit(2).all()

    offers = [{"offer_id": f"offer_{o.id}", "order_id": o.id} for o in orders]
    return {"offers": offers}

@router.post("/riders/{id}/offers/{offerId}/accept")
def accept_rider_offer(id: str, offerId: str, db: Session = Depends(get_db)):
    order_id = offerId.replace("offer_", "")
    order = db.query(OrderModel).filter(OrderModel.id == order_id).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order or offer not found")

    if order.assigned_rider_id and order.assigned_rider_id != id:
        raise HTTPException(status_code=400, detail="Offer already assigned to another rider")

    # Check rider capacity / batch limit (max 2 active orders per rider)
    active_count = db.query(OrderModel).filter(
        OrderModel.assigned_rider_id == id,
        OrderModel.status.in_([OrderStatus.ACCEPTED, OrderStatus.READY])
    ).count()

    if active_count >= 2:
        raise HTTPException(status_code=400, detail="Rider capacity limit reached (max 2 batched orders)")

    order.assigned_rider_id = id
    if order.status == OrderStatus.READY:
        order.status = OrderStatus.ACCEPTED

    db.commit()
    return {"status": "accepted", "order_id": order.id}

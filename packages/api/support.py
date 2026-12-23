from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel
from packages.core.database import SessionLocal, OrderModel

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class SupportQuery(BaseModel):
    order_id: str
    question: str

@router.post("/support/ask")
def support_ask(query: SupportQuery, db: Session = Depends(get_db)):
    """
    AI Support endpoint that answers 'where is my order?' and 'why is it late?'
    directly from real order data without hallucinating status.
    """
    order = db.query(OrderModel).filter(OrderModel.id == query.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    q = query.question.lower()

    if "where is my order" in q or "status" in q:
        answer = f"Your order {order.id} is currently in status: {order.status}."
        if order.assigned_rider_id:
            answer += f" It has been assigned to rider {order.assigned_rider_id}."
        else:
            answer += " We are currently finding the nearest available rider for your delivery."
        return {"answer": answer, "delay_reason": None}

    elif "late" in q or "why" in q:
        # Simple rule-based classification based on state
        if order.status == OrderStatus.PLACED or order.status == OrderStatus.PAID:
            reason = "Restaurant preparation is taking slightly longer than expected."
        elif order.status == OrderStatus.READY:
            reason = "Waiting for nearby delivery rider to accept the offer."
        elif order.status == OrderStatus.ACCEPTED:
            reason = "Rider is traveling to the restaurant/customer."
        else:
            reason = "Order is proceeding normally."

        return {"answer": f"Your order might be delayed because: {reason}", "delay_reason": reason}

    else:
        return {
            "answer": f"Order {order.id} status is {order.status}. Total amount: {order.total}.",
            "delay_reason": None
        }

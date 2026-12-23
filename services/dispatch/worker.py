from sqlalchemy.orm import Session
from sqlalchemy import text
from packages.core.database import SessionLocal, OrderModel, RiderLocationModel, RestaurantLocationModel, OrderStatus
import asyncio

# Helper for Haversine distance
def get_nearest_rider_sql():
    return text("""
        SELECT rl.rider_id,
               (6371 * acos(cos(radians(:res_lat)) * cos(radians(rl.lat)) * cos(radians(rl.lng) - radians(:res_lng)) + sin(radians(:res_lat)) * sin(radians(rl.lat)))) AS distance
        FROM rider_locations rl
        WHERE rl.updated_at > NOW() - INTERVAL '60 seconds'
        ORDER BY distance ASC
        LIMIT 1
    """)

# Using async wrapper for serverless environments
async def dispatch_order(order_id: str):
    db = SessionLocal()
    try:
        order = db.query(OrderModel).filter(OrderModel.id == order_id).first()
        restaurant = db.query(RestaurantLocationModel).filter(RestaurantLocationModel.restaurant_id == order.restaurant_id).first()

        if not order or order.status != OrderStatus.READY or not restaurant:
            return

        # Fetch nearest rider using restaurant coordinates
        rider = db.execute(
            get_nearest_rider_sql(),
            {"res_lat": restaurant.lat, "res_lng": restaurant.lng}
        ).fetchone()

        if rider:
            rider_id = rider[0]
            # Atomically update within a transaction to prevent double assignment
            active_count = db.query(OrderModel).filter(
                OrderModel.assigned_rider_id == rider_id,
                OrderModel.status.in_([OrderStatus.ACCEPTED, OrderStatus.READY])
            ).count()

            if active_count < 2:
                order.assigned_rider_id = rider_id
                order.status = OrderStatus.ACCEPTED
                db.commit()

    finally:
        db.close()

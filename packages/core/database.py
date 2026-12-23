from sqlalchemy import create_engine, Column, String, Float, DateTime, Enum as SQLEnum, Integer, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from datetime import datetime
import enum

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/tomato_db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class OrderStatus(str, enum.Enum):
    PLACED = "PLACED"
    PAID = "PAID"
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"

class OrderModel(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, index=True)
    customer_id = Column(String, index=True, nullable=False)
    restaurant_id = Column(String, index=True, nullable=False)
    status = Column(SQLEnum(OrderStatus), default=OrderStatus.PLACED, nullable=False)
    total = Column(Float, nullable=False)
    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    assigned_rider_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class RiderLocationModel(Base):
    __tablename__ = "rider_locations"

    rider_id = Column(String, primary_key=True, index=True)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class RestaurantLocationModel(Base):
    __tablename__ = "restaurant_locations"

    restaurant_id = Column(String, primary_key=True, index=True)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)

def init_db():
    Base.metadata.create_all(bind=engine)

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class User(BaseModel):
    id: Optional[str] = None
    name: str
    role: str  # DONOR, RECIPIENT, LOGISTICS
    address: Optional[str] = None
    latitude: float
    longitude: float
    contact_email: Optional[str] = None

class Donation(BaseModel):
    id: Optional[str] = None
    donor_id: Optional[str] = None
    donor_name: Optional[str] = "Donor Partner"
    food_name: str
    food_category: str  # Prepared, Produce, Bakery, Dairy
    quantity_kg: float
    expiry_time: datetime
    storage_type: str = "Room Temp"  # Room Temp, Refrigerated, Frozen
    latitude: float
    longitude: float
    status: str = "AVAILABLE"  # AVAILABLE, MATCHED, IN_TRANSIT, DELIVERED, EXPIRED

class Claim(BaseModel):
    id: Optional[str] = None
    donation_id: str
    recipient_id: str
    allocated_quantity_kg: float
    status: str = "PENDING"  # PENDING, IN_TRANSIT, COMPLETED

class MatchRecommendation(BaseModel):
    donation: Donation
    recipient_id: str
    match_score: float  # 0.0 - 1.0 (0% - 100%)
    urgency_level: str  # CRITICAL, HIGH, MEDIUM, LOW
    distance_km: float

class RoutePlan(BaseModel):
    driver_id: Optional[str] = "DRIVER_01"
    waypoint_order: List[str]
    total_distance_km: float
    total_time_minutes: float
    stops: List[dict]

from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from src.presentation.schemas.category import CategoryResponse
from src.presentation.schemas.customer import CustomerResponse
from src.presentation.schemas.equipment import EquipmentResponse


class ReservationLineRequest(BaseModel):
    category_id: str
    requested_size: str = Field(..., min_length=1, max_length=50)
    size_tolerance: float = Field(0.0, ge=0.0)
    quantity: int = Field(1, ge=1, le=50)
    assigned_equipment_item_id: Optional[str] = None


class ReservationCreateRequest(BaseModel):
    customer_id: str
    reserved_from: datetime
    reserved_to: datetime
    hold_until: Optional[datetime] = None
    notes: str = Field("", max_length=1000)
    items: List[ReservationLineRequest] = Field(..., min_length=1)


class ReservationExtendRequest(BaseModel):
    hold_until: datetime


class ReservationItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category_id: str
    requested_size: str
    size_tolerance: float
    quantity: int
    daily_rate_snapshot: Decimal
    late_penalty_rate_snapshot: Decimal
    assigned_equipment_item_id: Optional[str]
    category: Optional[CategoryResponse] = None
    assigned_equipment_item: Optional[EquipmentResponse] = None


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reservation_number: str
    customer_id: str
    reserved_from: datetime
    reserved_to: datetime
    hold_until: datetime
    status: str
    notes: str
    created_at: datetime
    customer: Optional[CustomerResponse] = None
    items: List[ReservationItemResponse] = []

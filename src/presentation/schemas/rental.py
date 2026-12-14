from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from src.presentation.schemas.customer import CustomerResponse
from src.presentation.schemas.equipment import EquipmentResponse


class RentalCreateRequest(BaseModel):
    customer_id: str
    rented_from: datetime
    expected_return_at: datetime
    equipment_item_ids: List[str] = Field(..., min_length=1)
    reservation_id: Optional[str] = None
    deposit_amount: Decimal = Field(Decimal("0.00"), ge=0)
    discount_amount: Decimal = Field(Decimal("0.00"), ge=0)
    notes: str = Field("", max_length=1000)


class DamageReportRequest(BaseModel):
    description: str = Field(..., min_length=2, max_length=1000)
    severity: str = Field("MODERATE")
    damage_fee: Decimal = Field(Decimal("0.00"), ge=0)
    service_type: str = Field("GENERAL_MAINTENANCE")


class ReturnItemRequest(BaseModel):
    rental_item_id: str
    damage: Optional[DamageReportRequest] = None


class RentalReturnRequest(BaseModel):
    items: List[ReturnItemRequest] = Field(..., min_length=1)
    returned_at: Optional[datetime] = None


class DamageRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rental_item_id: str
    equipment_item_id: str
    description: str
    severity: str
    damage_fee: Decimal
    deducted_from_deposit: Decimal
    auto_service_record_id: Optional[str]
    created_at: datetime


class RentalItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rental_id: str
    equipment_item_id: str
    picked_up_at: datetime
    expected_returned_at: datetime
    actual_returned_at: Optional[datetime]
    daily_rate_snapshot: Decimal
    late_penalty_rate_snapshot: Decimal
    billable_days_snapshot: int
    item_price_snapshot: Decimal
    penalty_amount: Decimal
    status: str
    equipment_item: Optional[EquipmentResponse] = None
    damage_record: Optional[DamageRecordResponse] = None


class RentalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    rental_number: str
    customer_id: str
    reservation_id: Optional[str]
    status: str
    rented_from: datetime
    expected_return_at: datetime
    deposit_amount: Decimal
    deposit_status: str
    deposit_refunded_amount: Decimal
    discount_amount: Decimal
    billable_days: int
    base_price: Decimal
    total_penalty: Decimal
    total_damage_fee: Decimal
    final_total_price: Decimal
    notes: str
    created_at: datetime
    closed_at: Optional[datetime]
    customer: Optional[CustomerResponse] = None
    items: List[RentalItemResponse] = []

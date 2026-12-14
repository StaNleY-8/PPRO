from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import List, Optional


@dataclass
class UserLoginInput:
    username: str
    password: str


@dataclass
class AuthTokenDTO:
    access_token: str
    token_type: str
    expires_in_minutes: int
    user_id: str
    username: str
    full_name: str
    role: str


@dataclass
class CategoryCreateInput:
    code: str
    name: str
    description: str = ""


@dataclass
class CategoryUpdateInput:
    name: Optional[str] = None
    description: Optional[str] = None


@dataclass
class EquipmentCreateInput:
    category_id: str
    inventory_number: str
    size_value: str
    manufacture_year: int
    wear_status: str = "GOOD"
    current_state: str = "AVAILABLE"
    notes: str = ""


@dataclass
class EquipmentUpdateInput:
    category_id: Optional[str] = None
    inventory_number: Optional[str] = None
    size_value: Optional[str] = None
    manufacture_year: Optional[int] = None
    wear_status: Optional[str] = None
    current_state: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class CustomerCreateInput:
    first_name: str
    last_name: str
    phone: str
    id_card_number: str
    notes: str = ""


@dataclass
class CustomerUpdateInput:
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    id_card_number: Optional[str] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None


@dataclass
class PricingTierCreateInput:
    category_id: str
    min_days: int
    max_days: Optional[int]
    daily_rate: Decimal
    late_penalty_per_day: Decimal
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None


@dataclass
class ReservationLineInput:
    category_id: str
    requested_size: str
    size_tolerance: float = 0.0
    quantity: int = 1
    assigned_equipment_item_id: Optional[str] = None


@dataclass
class ReservationCreateInput:
    customer_id: str
    reserved_from: datetime
    reserved_to: datetime
    items: List[ReservationLineInput]
    hold_until: Optional[datetime] = None
    notes: str = ""


@dataclass
class RentalCreateInput:
    customer_id: str
    rented_from: datetime
    expected_return_at: datetime
    equipment_item_ids: List[str]
    reservation_id: Optional[str] = None
    deposit_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    notes: str = ""


@dataclass
class DamageReportInput:
    description: str
    severity: str = "MODERATE"
    damage_fee: Decimal = Decimal("0.00")
    service_type: str = "GENERAL_MAINTENANCE"


@dataclass
class ReturnItemInput:
    rental_item_id: str
    damage: Optional[DamageReportInput] = None


@dataclass
class RentalReturnInput:
    items: List[ReturnItemInput]
    returned_at: Optional[datetime] = None


@dataclass
class ServiceCreateInput:
    equipment_item_id: str
    service_type: str
    description: str = ""
    status: str = "IN_PROGRESS"
    started_at: Optional[datetime] = None
    planned_finish_at: Optional[datetime] = None
    cost: Decimal = Decimal("0.00")


@dataclass
class ServiceCompleteInput:
    finished_at: Optional[datetime] = None
    cost: Optional[Decimal] = None
    description: Optional[str] = None

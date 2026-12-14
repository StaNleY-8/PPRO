from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from src.presentation.schemas.category import CategoryResponse


class PricingTierCreateRequest(BaseModel):
    category_id: str
    min_days: int = Field(1, ge=1)
    max_days: Optional[int] = Field(None, ge=1)
    daily_rate: Decimal = Field(..., ge=0)
    late_penalty_per_day: Decimal = Field(..., ge=0)
    valid_from: Optional[datetime] = None
    valid_to: Optional[datetime] = None


class PricingTierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category_id: str
    min_days: int
    max_days: Optional[int]
    daily_rate: Decimal
    late_penalty_per_day: Decimal
    valid_from: datetime
    valid_to: Optional[datetime]
    created_at: datetime
    category: Optional[CategoryResponse] = None


class PriceQuoteResponse(BaseModel):
    billable_days: int
    daily_rate: Decimal
    late_penalty_per_day: Decimal
    estimated_price: Decimal

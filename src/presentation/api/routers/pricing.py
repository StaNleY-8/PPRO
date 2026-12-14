from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import PricingTierCreateInput
from src.application.services.pricing_service import PricingService
from src.presentation.schemas.pricing import (
    PriceQuoteResponse,
    PricingTierCreateRequest,
    PricingTierResponse,
)

router = APIRouter(prefix="/api/v1/pricing", tags=["Ceník a tarifikace"])


@router.get("", response_model=List[PricingTierResponse], summary="Seznam cenových sazeb")
def list_pricing_tiers(
    category_id: Optional[str] = Query(None),
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
) -> List[PricingTierResponse]:
    service = PricingService(db)
    return service.get_all(category_id=category_id, active_only=active_only)


@router.get("/quote", response_model=PriceQuoteResponse, summary="Kalkulace ceny za termín a kategorii")
def quote_price(
    category_id: str = Query(...),
    start_at: datetime = Query(...),
    end_at: datetime = Query(...),
    db: Session = Depends(get_db),
) -> PriceQuoteResponse:
    service = PricingService(db)
    billable_days = service.calculate_billable_days(start_at, end_at)
    daily_rate, late_penalty = service.get_applicable_rates(category_id, billable_days)
    estimated = (daily_rate * Decimal(billable_days)).quantize(Decimal("0.01"))
    return PriceQuoteResponse(
        billable_days=billable_days,
        daily_rate=daily_rate,
        late_penalty_per_day=late_penalty,
        estimated_price=estimated,
    )


@router.post(
    "",
    response_model=PricingTierResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Přidání / změna cenové sazby s časovou platností (DEC-05)",
)
def create_pricing_tier(
    payload: PricingTierCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> PricingTierResponse:
    service = PricingService(db)
    return service.create_tier(
        PricingTierCreateInput(
            category_id=payload.category_id,
            min_days=payload.min_days,
            max_days=payload.max_days,
            daily_rate=payload.daily_rate,
            late_penalty_per_day=payload.late_penalty_per_day,
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
        )
    )

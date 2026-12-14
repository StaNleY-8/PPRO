from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import (
    DamageReportInput,
    RentalCreateInput,
    RentalReturnInput,
    ReturnItemInput,
)
from src.application.services.rental_service import RentalService
from src.presentation.schemas.rental import (
    RentalCreateRequest,
    RentalResponse,
    RentalReturnRequest,
)

router = APIRouter(prefix="/api/v1/rentals", tags=["Výpůjčky a vracení"])


@router.get("", response_model=List[RentalResponse], summary="Seznam výpůjček")
def list_rentals(
    status_filter: Optional[str] = Query(None, alias="status"),
    customer_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[RentalResponse]:
    service = RentalService(db)
    return service.get_all(status=status_filter, customer_id=customer_id)


@router.get("/{rental_id}", response_model=RentalResponse, summary="Detail výpůjčky")
def get_rental(rental_id: str, db: Session = Depends(get_db)) -> RentalResponse:
    service = RentalService(db)
    return service.get_by_id(rental_id)


@router.get("/{rental_id}/contract", summary="Tiskový náhled smlouvy / předávacího protokolu")
def get_rental_contract(rental_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    service = RentalService(db)
    return service.get_contract_preview(rental_id)


@router.post(
    "",
    response_model=RentalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Založení výpůjčky / výdej z rezervace",
)
def create_rental(
    payload: RentalCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> RentalResponse:
    service = RentalService(db)
    return service.create(
        RentalCreateInput(
            customer_id=payload.customer_id,
            rented_from=payload.rented_from,
            expected_return_at=payload.expected_return_at,
            equipment_item_ids=payload.equipment_item_ids,
            reservation_id=payload.reservation_id,
            deposit_amount=payload.deposit_amount,
            discount_amount=payload.discount_amount,
            notes=payload.notes,
        )
    )


@router.post(
    "/{rental_id}/return",
    response_model=RentalResponse,
    summary="Vrácení položek výpůjčky (včetně částečného vrácení, penále a poškození)",
)
def return_rental_items(
    rental_id: str,
    payload: RentalReturnRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> RentalResponse:
    service = RentalService(db)
    return service.return_items(
        rental_id,
        RentalReturnInput(
            returned_at=payload.returned_at,
            items=[
                ReturnItemInput(
                    rental_item_id=item.rental_item_id,
                    damage=(
                        DamageReportInput(
                            description=item.damage.description,
                            severity=item.damage.severity,
                            damage_fee=item.damage.damage_fee,
                            service_type=item.damage.service_type,
                        )
                        if item.damage is not None
                        else None
                    ),
                )
                for item in payload.items
            ],
        ),
    )

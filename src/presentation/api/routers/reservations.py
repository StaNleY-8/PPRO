from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import ReservationCreateInput, ReservationLineInput
from src.application.services.reservation_service import ReservationService
from src.presentation.schemas.equipment import EquipmentResponse
from src.presentation.schemas.reservation import (
    ReservationCreateRequest,
    ReservationExtendRequest,
    ReservationResponse,
)

router = APIRouter(prefix="/api/v1/reservations", tags=["Rezervace"])


@router.get("", response_model=List[ReservationResponse], summary="Seznam rezervací (s automatickou kontrolou expirace)")
def list_reservations(
    status_filter: Optional[str] = Query(None, alias="status"),
    customer_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[ReservationResponse]:
    service = ReservationService(db)
    return service.get_all(status=status_filter, customer_id=customer_id)


@router.post("/refresh-expirations", summary="Vyhodnocení expirovaných rezervací po limitním čase (DEC-02)")
def refresh_expirations(
    current_user: Annotated[User, Depends(get_current_user)],
    at_time: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
) -> Dict[str, int]:
    service = ReservationService(db)
    count = service.refresh_expirations(now=at_time)
    return {"expired_marked": count}


@router.get("/{reservation_id}", response_model=ReservationResponse, summary="Detail rezervace")
def get_reservation(reservation_id: str, db: Session = Depends(get_db)) -> ReservationResponse:
    service = ReservationService(db)
    return service.get_by_id(reservation_id)


@router.get("/{reservation_id}/suggested-items", summary="Doporučení konkrétních kusů k výdeji dle opotřebení (DEC-01)")
def suggest_items(reservation_id: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    service = ReservationService(db)
    suggestions = service.suggest_items(reservation_id)
    return [
        {
            "reservation_item_id": s["reservation_item_id"],
            "category_id": s["category_id"],
            "requested_size": s["requested_size"],
            "quantity": s["quantity"],
            "suggested_items": [EquipmentResponse.model_validate(it) for it in s["suggested_items"]],
        }
        for s in suggestions
    ]


@router.post(
    "",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Vytvoření rezervace bez overbookingu (DEC-01)",
)
def create_reservation(
    payload: ReservationCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ReservationResponse:
    service = ReservationService(db)
    return service.create(
        ReservationCreateInput(
            customer_id=payload.customer_id,
            reserved_from=payload.reserved_from,
            reserved_to=payload.reserved_to,
            hold_until=payload.hold_until,
            notes=payload.notes,
            items=[
                ReservationLineInput(
                    category_id=line.category_id,
                    requested_size=line.requested_size,
                    size_tolerance=line.size_tolerance,
                    quantity=line.quantity,
                    assigned_equipment_item_id=line.assigned_equipment_item_id,
                )
                for line in payload.items
            ],
        )
    )


@router.post("/{reservation_id}/extend", response_model=ReservationResponse, summary="Prodloužení platnosti rezervace")
def extend_reservation(
    reservation_id: str,
    payload: ReservationExtendRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ReservationResponse:
    service = ReservationService(db)
    return service.extend_hold(reservation_id, payload.hold_until)


@router.post("/{reservation_id}/release", response_model=ReservationResponse, summary="Uvolnění expirované rezervace")
def release_reservation(
    reservation_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ReservationResponse:
    service = ReservationService(db)
    return service.release_expired(reservation_id)


@router.post("/{reservation_id}/cancel", response_model=ReservationResponse, summary="Zrušení rezervace")
def cancel_reservation(
    reservation_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ReservationResponse:
    service = ReservationService(db)
    return service.cancel(reservation_id)

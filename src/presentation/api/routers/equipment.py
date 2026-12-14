from datetime import datetime
from typing import List, Optional, Annotated, Any, Dict
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import EquipmentCreateInput, EquipmentUpdateInput
from src.application.services.availability_service import AvailabilityService
from src.application.services.equipment_service import EquipmentService
from src.presentation.schemas.equipment import (
    EquipmentResponse,
    EquipmentCreateRequest,
    EquipmentUpdateRequest,
)

router = APIRouter(prefix="/api/v1/equipment", tags=["Inventář vybavení"])


@router.get("/dispatch-board", summary="Rychlý dispečink dostupnosti pro sobotu ráno")
def get_dispatch_board(
    at_time: Optional[datetime] = Query(None, description="Referenční čas (výchozí nyní)"),
    window_hours: int = Query(8, ge=1, le=72, description="Okno v hodinách pro kontrolu rezervací"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    service = AvailabilityService(db)
    return service.get_dispatch_board(at_time=at_time, window_hours=window_hours)


@router.get("", response_model=List[EquipmentResponse], summary="Seznam inventáře s filtrováním")
def list_equipment(
    category_id: Optional[str] = Query(None, description="Filtrovat podle ID kategorie"),
    current_state: Optional[str] = Query(None, description="Filtrovat podle stavu (AVAILABLE, IN_SERVICE...)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> List[EquipmentResponse]:
    service = EquipmentService(db)
    return service.get_all(
        category_id=category_id,
        current_state=current_state,
        skip=skip,
        limit=limit,
    )


@router.get("/{item_id}", response_model=EquipmentResponse, summary="Detail konkrétního kusu vybavení")
def get_equipment_item(item_id: str, db: Session = Depends(get_db)) -> EquipmentResponse:
    service = EquipmentService(db)
    return service.get_by_id(item_id)


@router.get("/{item_id}/history", summary="Kompletní historie výpůjček a servisu kusu")
def get_equipment_history(item_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    service = EquipmentService(db)
    raw = service.get_history(item_id)
    item = raw["item"]
    return {
        "item": EquipmentResponse.model_validate(item),
        "rental_history": [
            {
                "rental_item_id": ri.id,
                "rental_id": ri.rental_id,
                "rental_number": ri.rental.rental_number if ri.rental else "",
                "customer_name": ri.rental.customer.full_name if ri.rental and ri.rental.customer else "",
                "picked_up_at": ri.picked_up_at,
                "expected_returned_at": ri.expected_returned_at,
                "actual_returned_at": ri.actual_returned_at,
                "status": ri.status,
                "item_price_snapshot": ri.item_price_snapshot,
                "penalty_amount": ri.penalty_amount,
                "damage_description": ri.damage_record.description if ri.damage_record else None,
            }
            for ri in raw["rental_history"]
        ],
        "service_history": [
            {
                "id": sr.id,
                "service_type": sr.service_type,
                "status": sr.status,
                "started_at": sr.started_at,
                "planned_finish_at": sr.planned_finish_at,
                "finished_at": sr.finished_at,
                "description": sr.description,
                "cost": sr.cost,
            }
            for sr in raw["service_history"]
        ],
    }


@router.post(
    "",
    response_model=EquipmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Zaevidování nového kusu vybavení (vyžaduje přihlášení)",
)
def create_equipment_item(
    payload: EquipmentCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> EquipmentResponse:
    service = EquipmentService(db)
    return service.create(
        EquipmentCreateInput(
            category_id=payload.category_id,
            inventory_number=payload.inventory_number,
            size_value=payload.size_value,
            manufacture_year=payload.manufacture_year,
            wear_status=payload.wear_status,
            current_state=payload.current_state,
            notes=payload.notes,
        )
    )


@router.put(
    "/{item_id}",
    response_model=EquipmentResponse,
    summary="Úprava údajů / stavu vybavení (vyžaduje přihlášení)",
)
def update_equipment_item(
    item_id: str,
    payload: EquipmentUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> EquipmentResponse:
    service = EquipmentService(db)
    return service.update(
        item_id,
        EquipmentUpdateInput(
            category_id=payload.category_id,
            inventory_number=payload.inventory_number,
            size_value=payload.size_value,
            manufacture_year=payload.manufacture_year,
            wear_status=payload.wear_status,
            current_state=payload.current_state,
            notes=payload.notes,
        ),
    )


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Smazání kusu bez historie (vyžaduje přihlášení)",
)
def delete_equipment_item(
    item_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    service = EquipmentService(db)
    service.delete(item_id)

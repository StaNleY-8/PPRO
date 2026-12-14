from typing import Annotated, Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import ServiceCompleteInput, ServiceCreateInput
from src.application.services.service_service import ServiceRecordService
from src.presentation.schemas.service_record import (
    ServiceCompleteRequest,
    ServiceCreateRequest,
    ServiceRecordResponse,
)

router = APIRouter(prefix="/api/v1/services", tags=["Servisní kniha"])


@router.get("", response_model=List[ServiceRecordResponse], summary="Seznam servisních záznamů")
def list_services(
    status_filter: Optional[str] = Query(None, alias="status"),
    equipment_item_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> List[ServiceRecordResponse]:
    service = ServiceRecordService(db)
    return service.get_all(status=status_filter, equipment_item_id=equipment_item_id)


@router.get("/active", summary="Přehled kusů aktuálně v servisu včetně doby trvání")
def list_active_services(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    service = ServiceRecordService(db)
    return service.get_active_overview()


@router.post(
    "",
    response_model=ServiceRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Odeslání kusu na servis nebo plánovaná odstávka",
)
def create_service_record(
    payload: ServiceCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ServiceRecordResponse:
    service = ServiceRecordService(db)
    return service.create(
        ServiceCreateInput(
            equipment_item_id=payload.equipment_item_id,
            service_type=payload.service_type,
            status=payload.status,
            started_at=payload.started_at,
            planned_finish_at=payload.planned_finish_at,
            description=payload.description,
            cost=payload.cost,
        )
    )


@router.post("/{record_id}/complete", response_model=ServiceRecordResponse, summary="Dokončení servisu a uvolnění kusu")
def complete_service_record(
    record_id: str,
    payload: ServiceCompleteRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> ServiceRecordResponse:
    service = ServiceRecordService(db)
    return service.complete(
        record_id,
        ServiceCompleteInput(
            finished_at=payload.finished_at,
            cost=payload.cost,
            description=payload.description,
        ),
    )

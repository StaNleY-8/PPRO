from typing import Annotated, List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import CustomerCreateInput, CustomerUpdateInput
from src.application.services.customer_service import CustomerService
from src.presentation.schemas.customer import (
    CustomerCreateRequest,
    CustomerResponse,
    CustomerUpdateRequest,
)

router = APIRouter(prefix="/api/v1/customers", tags=["Zákazníci"])


@router.get("", response_model=List[CustomerResponse], summary="Seznam a vyhledávání zákazníků")
def list_customers(
    search: Optional[str] = Query(None, description="Hledat podle jména, telefonu nebo dokladu"),
    active_only: bool = Query(False),
    db: Session = Depends(get_db),
) -> List[CustomerResponse]:
    service = CustomerService(db)
    return service.get_all(search=search, active_only=active_only)


@router.get("/{customer_id}", response_model=CustomerResponse, summary="Detail zákazníka")
def get_customer(customer_id: str, db: Session = Depends(get_db)) -> CustomerResponse:
    service = CustomerService(db)
    return service.get_by_id(customer_id)


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrace nového zákazníka (vyžaduje přihlášení)",
)
def create_customer(
    payload: CustomerCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> CustomerResponse:
    service = CustomerService(db)
    return service.create(
        CustomerCreateInput(
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone=payload.phone,
            id_card_number=payload.id_card_number,
            notes=payload.notes,
        )
    )


@router.put("/{customer_id}", response_model=CustomerResponse, summary="Úprava údajů zákazníka (vyžaduje přihlášení)")
def update_customer(
    customer_id: str,
    payload: CustomerUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> CustomerResponse:
    service = CustomerService(db)
    return service.update(
        customer_id,
        CustomerUpdateInput(
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone=payload.phone,
            id_card_number=payload.id_card_number,
            notes=payload.notes,
            is_active=payload.is_active,
        ),
    )


@router.delete(
    "/{customer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Smazání zákazníka bez historie (vyžaduje přihlášení)",
)
def delete_customer(
    customer_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    service = CustomerService(db)
    service.delete(customer_id)

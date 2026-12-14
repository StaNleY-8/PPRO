from typing import List, Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from src.infrastructure.database import get_db
from src.presentation.api.dependencies import get_current_user
from src.domain.models.user import User
from src.application.dtos import CategoryCreateInput, CategoryUpdateInput
from src.application.services.category_service import CategoryService
from src.presentation.schemas.category import (
    CategoryResponse,
    CategoryCreateRequest,
    CategoryUpdateRequest,
)

router = APIRouter(prefix="/api/v1/categories", tags=["Kategorie vybavení"])


@router.get("", response_model=List[CategoryResponse], summary="Seznam všech kategorií")
def list_categories(db: Session = Depends(get_db)) -> List[CategoryResponse]:
    service = CategoryService(db)
    return service.get_all()


@router.get("/{category_id}", response_model=CategoryResponse, summary="Detail kategorie")
def get_category(category_id: str, db: Session = Depends(get_db)) -> CategoryResponse:
    service = CategoryService(db)
    return service.get_by_id(category_id)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Vytvoření nové kategorie (vyžaduje přihlášení)",
)
def create_category(
    payload: CategoryCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> CategoryResponse:
    service = CategoryService(db)
    return service.create(
        CategoryCreateInput(code=payload.code, name=payload.name, description=payload.description)
    )


@router.put("/{category_id}", response_model=CategoryResponse, summary="Úprava kategorie (vyžaduje přihlášení)")
def update_category(
    category_id: str,
    payload: CategoryUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> CategoryResponse:
    service = CategoryService(db)
    return service.update(
        category_id,
        CategoryUpdateInput(name=payload.name, description=payload.description),
    )


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Smazání kategorie (vyžaduje přihlášení)",
)
def delete_category(
    category_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
) -> None:
    service = CategoryService(db)
    service.delete(category_id)

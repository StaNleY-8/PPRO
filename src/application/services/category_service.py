from typing import List
from sqlalchemy.orm import Session
from src.domain.exceptions import NotFoundError, ValidationError
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.models.category import EquipmentCategory
from src.application.dtos import CategoryCreateInput, CategoryUpdateInput


class CategoryService:
    def __init__(self, db: Session):
        self.category_repo = CategoryRepository(db)

    def get_all(self) -> List[EquipmentCategory]:
        return self.category_repo.get_all()

    def get_by_id(self, category_id: str) -> EquipmentCategory:
        category = self.category_repo.get_by_id(category_id)
        if not category:
            raise NotFoundError(f"Kategorie s ID '{category_id}' nebyla nalezena.")
        return category

    def create(self, data: CategoryCreateInput) -> EquipmentCategory:
        code_clean = data.code.strip().upper()
        existing = self.category_repo.get_by_code(code_clean)
        if existing:
            raise ValidationError(f"Kategorie s kódem '{code_clean}' již existuje.")
        category = EquipmentCategory(
            code=code_clean,
            name=data.name.strip(),
            description=data.description.strip(),
        )
        return self.category_repo.create(category)

    def update(self, category_id: str, data: CategoryUpdateInput) -> EquipmentCategory:
        category = self.get_by_id(category_id)
        if data.name is not None:
            category.name = data.name.strip()
        if data.description is not None:
            category.description = data.description.strip()
        return self.category_repo.update(category)

    def delete(self, category_id: str) -> None:
        category = self.get_by_id(category_id)
        if category.items:
            raise ValidationError("Kategorii nelze smazat, protože obsahuje přiřazené vybavení.")
        self.category_repo.delete(category)

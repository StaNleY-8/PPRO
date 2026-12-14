from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import select
from src.domain.models.category import EquipmentCategory


class CategoryRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, category_id: str) -> Optional[EquipmentCategory]:
        return self.db.get(EquipmentCategory, category_id)

    def get_by_code(self, code: str) -> Optional[EquipmentCategory]:
        stmt = select(EquipmentCategory).where(EquipmentCategory.code == code)
        return self.db.scalars(stmt).first()

    def get_all(self) -> List[EquipmentCategory]:
        stmt = select(EquipmentCategory).order_by(EquipmentCategory.name)
        return list(self.db.scalars(stmt).all())

    def create(self, category: EquipmentCategory) -> EquipmentCategory:
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def update(self, category: EquipmentCategory) -> EquipmentCategory:
        self.db.commit()
        self.db.refresh(category)
        return category

    def delete(self, category: EquipmentCategory) -> None:
        self.db.delete(category)
        self.db.commit()

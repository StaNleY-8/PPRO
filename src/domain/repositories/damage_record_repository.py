from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.damage_record import DamageRecord
from src.domain.models.equipment import EquipmentItem


class DamageRecordRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_equipment_id(self, equipment_item_id: str) -> List[DamageRecord]:
        stmt = (
            select(DamageRecord)
            .options(joinedload(DamageRecord.equipment_item).joinedload(EquipmentItem.category))
            .where(DamageRecord.equipment_item_id == equipment_item_id)
            .order_by(DamageRecord.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_by_rental_item_id(self, rental_item_id: str) -> Optional[DamageRecord]:
        stmt = select(DamageRecord).where(DamageRecord.rental_item_id == rental_item_id)
        return self.db.scalars(stmt).first()

    def create(self, record: DamageRecord) -> DamageRecord:
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

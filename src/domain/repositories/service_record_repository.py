from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.service_record import ServiceRecord
from src.domain.models.equipment import EquipmentItem


class ServiceRecordRepository:
    def __init__(self, db: Session):
        self.db = db

    def _base_stmt(self):
        return select(ServiceRecord).options(
            joinedload(ServiceRecord.equipment_item).joinedload(EquipmentItem.category)
        )

    def get_by_id(self, record_id: str) -> Optional[ServiceRecord]:
        stmt = self._base_stmt().where(ServiceRecord.id == record_id)
        return self.db.scalars(stmt).first()

    def get_all(self, status: Optional[str] = None, equipment_item_id: Optional[str] = None) -> List[ServiceRecord]:
        stmt = self._base_stmt().order_by(ServiceRecord.started_at.desc())
        if status:
            stmt = stmt.where(ServiceRecord.status == status)
        if equipment_item_id:
            stmt = stmt.where(ServiceRecord.equipment_item_id == equipment_item_id)
        return list(self.db.scalars(stmt).all())

    def get_active_or_planned(self, equipment_item_id: Optional[str] = None) -> List[ServiceRecord]:
        stmt = self._base_stmt().where(ServiceRecord.status.in_(["PLANNED", "IN_PROGRESS"]))
        if equipment_item_id:
            stmt = stmt.where(ServiceRecord.equipment_item_id == equipment_item_id)
        return list(self.db.scalars(stmt).all())

    def create(self, record: ServiceRecord) -> ServiceRecord:
        self.db.add(record)
        self.db.commit()
        return self.get_by_id(record.id) or record

    def update(self, record: ServiceRecord) -> ServiceRecord:
        self.db.commit()
        return self.get_by_id(record.id) or record

from typing import Optional, List
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select
from src.domain.models.equipment import EquipmentItem
from src.domain.models.rental import RentalItem, Rental
from src.domain.models.service_record import ServiceRecord
from src.domain.models.damage_record import DamageRecord
from src.domain.models.reservation import ReservationItem


class EquipmentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, item_id: str) -> Optional[EquipmentItem]:
        stmt = (
            select(EquipmentItem)
            .options(joinedload(EquipmentItem.category))
            .where(EquipmentItem.id == item_id)
        )
        return self.db.scalars(stmt).first()

    def get_by_inventory_number(self, inventory_number: str) -> Optional[EquipmentItem]:
        stmt = (
            select(EquipmentItem)
            .options(joinedload(EquipmentItem.category))
            .where(EquipmentItem.inventory_number == inventory_number)
        )
        return self.db.scalars(stmt).first()

    def get_all(
        self,
        category_id: Optional[str] = None,
        current_state: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[EquipmentItem]:
        stmt = (
            select(EquipmentItem)
            .options(joinedload(EquipmentItem.category))
            .order_by(EquipmentItem.inventory_number)
        )
        if category_id:
            stmt = stmt.where(EquipmentItem.category_id == category_id)
        if current_state:
            stmt = stmt.where(EquipmentItem.current_state == current_state)
        stmt = stmt.offset(skip).limit(limit)
        return list(self.db.scalars(stmt).all())

    def create(self, item: EquipmentItem) -> EquipmentItem:
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return self.get_by_id(item.id) or item

    def update(self, item: EquipmentItem) -> EquipmentItem:
        self.db.commit()
        self.db.refresh(item)
        return self.get_by_id(item.id) or item

    def delete(self, item: EquipmentItem) -> None:
        self.db.delete(item)
        self.db.commit()

    def has_history(self, item_id: str) -> bool:
        has_rental = self.db.scalars(select(RentalItem.id).where(RentalItem.equipment_item_id == item_id).limit(1)).first()
        if has_rental:
            return True
        has_service = self.db.scalars(select(ServiceRecord.id).where(ServiceRecord.equipment_item_id == item_id).limit(1)).first()
        if has_service:
            return True
        has_damage = self.db.scalars(select(DamageRecord.id).where(DamageRecord.equipment_item_id == item_id).limit(1)).first()
        if has_damage:
            return True
        has_res = self.db.scalars(
            select(ReservationItem.id).where(ReservationItem.assigned_equipment_item_id == item_id).limit(1)
        ).first()
        return bool(has_res)

    def get_rental_history(self, item_id: str) -> List[RentalItem]:
        stmt = (
            select(RentalItem)
            .join(Rental)
            .options(joinedload(RentalItem.rental).joinedload(Rental.customer), joinedload(RentalItem.damage_record))
            .where(RentalItem.equipment_item_id == item_id)
            .order_by(RentalItem.picked_up_at.desc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_service_history(self, item_id: str) -> List[ServiceRecord]:
        stmt = (
            select(ServiceRecord)
            .where(ServiceRecord.equipment_item_id == item_id)
            .order_by(ServiceRecord.started_at.desc())
        )
        return list(self.db.scalars(stmt).all())

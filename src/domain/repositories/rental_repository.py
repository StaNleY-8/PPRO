from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.rental import Rental, RentalItem
from src.domain.models.equipment import EquipmentItem


class RentalRepository:
    def __init__(self, db: Session):
        self.db = db

    def _base_stmt(self):
        return select(Rental).options(
            joinedload(Rental.customer),
            joinedload(Rental.reservation),
            joinedload(Rental.items)
            .joinedload(RentalItem.equipment_item)
            .joinedload(EquipmentItem.category),
            joinedload(Rental.items).joinedload(RentalItem.damage_record),
        )

    def get_by_id(self, rental_id: str) -> Optional[Rental]:
        stmt = self._base_stmt().where(Rental.id == rental_id)
        return self.db.scalars(stmt).unique().first()

    def get_by_number(self, rental_number: str) -> Optional[Rental]:
        stmt = self._base_stmt().where(Rental.rental_number == rental_number)
        return self.db.scalars(stmt).unique().first()

    def get_all(self, status: Optional[str] = None, customer_id: Optional[str] = None) -> List[Rental]:
        stmt = self._base_stmt().order_by(Rental.created_at.desc())
        if status:
            stmt = stmt.where(Rental.status == status)
        if customer_id:
            stmt = stmt.where(Rental.customer_id == customer_id)
        return list(self.db.scalars(stmt).unique().all())

    def get_issued_items(self) -> List[RentalItem]:
        stmt = (
            select(RentalItem)
            .join(Rental)
            .options(
                joinedload(RentalItem.rental).joinedload(Rental.customer),
                joinedload(RentalItem.equipment_item).joinedload(EquipmentItem.category),
            )
            .where(RentalItem.status == "ISSUED", Rental.status != "CANCELLED")
            .order_by(RentalItem.expected_returned_at.asc())
        )
        return list(self.db.scalars(stmt).unique().all())

    def get_all_rental_items(self) -> List[RentalItem]:
        stmt = (
            select(RentalItem)
            .join(Rental)
            .options(
                joinedload(RentalItem.rental).joinedload(Rental.customer),
                joinedload(RentalItem.equipment_item).joinedload(EquipmentItem.category),
                joinedload(RentalItem.damage_record),
            )
            .where(Rental.status != "CANCELLED")
        )
        return list(self.db.scalars(stmt).unique().all())

    def count_all(self) -> int:
        return len(list(self.db.scalars(select(Rental.id)).all()))

    def create(self, rental: Rental) -> Rental:
        self.db.add(rental)
        self.db.commit()
        return self.get_by_id(rental.id) or rental

    def update(self, rental: Rental) -> Rental:
        self.db.commit()
        return self.get_by_id(rental.id) or rental

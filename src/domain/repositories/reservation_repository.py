from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.reservation import Reservation, ReservationItem


class ReservationRepository:
    def __init__(self, db: Session):
        self.db = db

    def _base_stmt(self):
        return select(Reservation).options(
            joinedload(Reservation.customer),
            joinedload(Reservation.items).joinedload(ReservationItem.category),
            joinedload(Reservation.items).joinedload(ReservationItem.assigned_equipment_item),
        )

    def get_by_id(self, reservation_id: str) -> Optional[Reservation]:
        stmt = self._base_stmt().where(Reservation.id == reservation_id)
        return self.db.scalars(stmt).unique().first()

    def get_by_number(self, reservation_number: str) -> Optional[Reservation]:
        stmt = self._base_stmt().where(Reservation.reservation_number == reservation_number)
        return self.db.scalars(stmt).unique().first()

    def get_all(self, status: Optional[str] = None, customer_id: Optional[str] = None) -> List[Reservation]:
        stmt = self._base_stmt().order_by(Reservation.reserved_from.asc())
        if status:
            stmt = stmt.where(Reservation.status == status)
        if customer_id:
            stmt = stmt.where(Reservation.customer_id == customer_id)
        return list(self.db.scalars(stmt).unique().all())

    def get_active_or_expired(self) -> List[Reservation]:
        stmt = self._base_stmt().where(Reservation.status.in_(["ACTIVE", "EXPIRED_PENDING_RELEASE"]))
        return list(self.db.scalars(stmt).unique().all())

    def count_all(self) -> int:
        return len(list(self.db.scalars(select(Reservation.id)).all()))

    def create(self, reservation: Reservation) -> Reservation:
        self.db.add(reservation)
        self.db.commit()
        return self.get_by_id(reservation.id) or reservation

    def update(self, reservation: Reservation) -> Reservation:
        self.db.commit()
        return self.get_by_id(reservation.id) or reservation

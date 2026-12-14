import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base
from src.domain.time_utils import utc_now

if TYPE_CHECKING:
    from src.domain.models.customer import Customer
    from src.domain.models.category import EquipmentCategory
    from src.domain.models.equipment import EquipmentItem


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    reservation_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), nullable=False, index=True)
    reserved_from: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    reserved_to: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    hold_until: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False, index=True)
    # ACTIVE, EXPIRED_PENDING_RELEASE, CONVERTED, CANCELLED, RELEASED
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="reservations")
    items: Mapped[List["ReservationItem"]] = relationship(
        "ReservationItem", back_populates="reservation", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Reservation(number={self.reservation_number}, status={self.status})>"


class ReservationItem(Base):
    __tablename__ = "reservation_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    reservation_id: Mapped[str] = mapped_column(String(36), ForeignKey("reservations.id"), nullable=False, index=True)
    category_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment_categories.id"), nullable=False, index=True)
    requested_size: Mapped[str] = mapped_column(String(50), nullable=False)
    size_tolerance: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    daily_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    late_penalty_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    assigned_equipment_item_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("equipment_items.id"), nullable=True, index=True
    )

    reservation: Mapped["Reservation"] = relationship("Reservation", back_populates="items")
    category: Mapped["EquipmentCategory"] = relationship("EquipmentCategory")
    assigned_equipment_item: Mapped[Optional["EquipmentItem"]] = relationship("EquipmentItem")

    def __repr__(self) -> str:
        return f"<ReservationItem(cat={self.category_id}, size={self.requested_size}, qty={self.quantity})>"

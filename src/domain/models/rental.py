import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base
from src.domain.time_utils import utc_now

if TYPE_CHECKING:
    from src.domain.models.customer import Customer
    from src.domain.models.equipment import EquipmentItem
    from src.domain.models.reservation import Reservation
    from src.domain.models.damage_record import DamageRecord


class Rental(Base):
    __tablename__ = "rentals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    rental_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), ForeignKey("customers.id"), nullable=False, index=True)
    reservation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("reservations.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(30), default="OPEN", nullable=False, index=True)
    # OPEN, PARTIALLY_RETURNED, RETURNED, CANCELLED
    rented_from: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    expected_return_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    deposit_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    deposit_status: Mapped[str] = mapped_column(String(30), default="NOT_REQUIRED", nullable=False)
    # NOT_REQUIRED, HELD, PARTIALLY_REFUNDED, REFUNDED
    deposit_refunded_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    billable_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    total_penalty: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    total_damage_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    final_total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="rentals")
    reservation: Mapped[Optional["Reservation"]] = relationship("Reservation")
    items: Mapped[List["RentalItem"]] = relationship(
        "RentalItem", back_populates="rental", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Rental(number={self.rental_number}, status={self.status})>"


class RentalItem(Base):
    """Asociační entita realizující M:N vazbu mezi Rental a EquipmentItem."""

    __tablename__ = "rental_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    rental_id: Mapped[str] = mapped_column(String(36), ForeignKey("rentals.id"), nullable=False, index=True)
    equipment_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("equipment_items.id"), nullable=False, index=True
    )
    picked_up_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expected_returned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    actual_returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    daily_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    late_penalty_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    billable_days_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    item_price_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    penalty_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ISSUED", nullable=False, index=True)
    # ISSUED, RETURNED, DAMAGED

    rental: Mapped["Rental"] = relationship("Rental", back_populates="items")
    equipment_item: Mapped["EquipmentItem"] = relationship("EquipmentItem", back_populates="rental_items")
    damage_record: Mapped[Optional["DamageRecord"]] = relationship(
        "DamageRecord", back_populates="rental_item", uselist=False
    )

    def __repr__(self) -> str:
        return f"<RentalItem(rental={self.rental_id}, item={self.equipment_item_id}, status={self.status})>"

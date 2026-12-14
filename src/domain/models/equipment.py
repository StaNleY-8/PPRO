import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base

if TYPE_CHECKING:
    from src.domain.models.category import EquipmentCategory
    from src.domain.models.rental import RentalItem
    from src.domain.models.service_record import ServiceRecord
    from src.domain.models.damage_record import DamageRecord


class EquipmentItem(Base):
    __tablename__ = "equipment_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    category_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment_categories.id"), nullable=False, index=True)
    inventory_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    size_value: Mapped[str] = mapped_column(String(50), nullable=False)  # např. "170 cm", "EU 42"
    manufacture_year: Mapped[int] = mapped_column(Integer, nullable=False)
    wear_status: Mapped[str] = mapped_column(String(30), default="GOOD", nullable=False)  # NEW, GOOD, WORN, DAMAGED
    current_state: Mapped[str] = mapped_column(String(30), default="AVAILABLE", nullable=False)  # AVAILABLE, RESERVED, RENTED, IN_SERVICE, RETIRED
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    category: Mapped["EquipmentCategory"] = relationship("EquipmentCategory", back_populates="items")
    rental_items: Mapped[List["RentalItem"]] = relationship("RentalItem", back_populates="equipment_item")
    service_records: Mapped[List["ServiceRecord"]] = relationship("ServiceRecord", back_populates="equipment_item")
    damage_records: Mapped[List["DamageRecord"]] = relationship("DamageRecord", back_populates="equipment_item")

    def __repr__(self) -> str:
        return f"<EquipmentItem(inv={self.inventory_number}, state={self.current_state})>"

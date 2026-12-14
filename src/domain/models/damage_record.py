import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional
from sqlalchemy import String, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base
from src.domain.time_utils import utc_now

if TYPE_CHECKING:
    from src.domain.models.equipment import EquipmentItem
    from src.domain.models.rental import RentalItem
    from src.domain.models.service_record import ServiceRecord


class DamageRecord(Base):
    __tablename__ = "damage_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    rental_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("rental_items.id"), unique=True, nullable=False, index=True
    )
    equipment_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("equipment_items.id"), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(30), default="MODERATE", nullable=False)
    # MINOR, MODERATE, SEVERE, TOTAL_LOSS
    damage_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    deducted_from_deposit: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    auto_service_record_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("service_records.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    rental_item: Mapped["RentalItem"] = relationship("RentalItem", back_populates="damage_record")
    equipment_item: Mapped["EquipmentItem"] = relationship("EquipmentItem", back_populates="damage_records")
    auto_service_record: Mapped[Optional["ServiceRecord"]] = relationship("ServiceRecord")

    def __repr__(self) -> str:
        return f"<DamageRecord(item={self.equipment_item_id}, severity={self.severity}, fee={self.damage_fee})>"

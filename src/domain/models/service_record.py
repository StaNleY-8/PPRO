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


class ServiceRecord(Base):
    __tablename__ = "service_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    equipment_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("equipment_items.id"), nullable=False, index=True
    )
    service_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # EDGE_SHARPENING, WAXING, BASE_REPAIR, BINDING_CHECK, GENERAL_MAINTENANCE
    status: Mapped[str] = mapped_column(String(30), default="IN_PROGRESS", nullable=False, index=True)
    # PLANNED, IN_PROGRESS, COMPLETED
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False, index=True)
    planned_finish_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    equipment_item: Mapped["EquipmentItem"] = relationship("EquipmentItem", back_populates="service_records")

    def __repr__(self) -> str:
        return f"<ServiceRecord(item={self.equipment_item_id}, type={self.service_type}, status={self.status})>"

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, List
from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base

if TYPE_CHECKING:
    from src.domain.models.equipment import EquipmentItem
    from src.domain.models.pricing import PricingTier


class EquipmentCategory(Base):
    __tablename__ = "equipment_categories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)

    items: Mapped[List["EquipmentItem"]] = relationship("EquipmentItem", back_populates="category")
    pricing_tiers: Mapped[List["PricingTier"]] = relationship("PricingTier", back_populates="category")

    def __repr__(self) -> str:
        return f"<EquipmentCategory(id={self.id}, code={self.code}, name={self.name})>"

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.infrastructure.database import Base
from src.domain.time_utils import utc_now

if TYPE_CHECKING:
    from src.domain.models.category import EquipmentCategory


class PricingTier(Base):
    __tablename__ = "pricing_tiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    category_id: Mapped[str] = mapped_column(String(36), ForeignKey("equipment_categories.id"), nullable=False, index=True)
    min_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    daily_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    late_penalty_per_day: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    valid_to: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    category: Mapped["EquipmentCategory"] = relationship("EquipmentCategory", back_populates="pricing_tiers")

    def __repr__(self) -> str:
        return f"<PricingTier(cat={self.category_id}, days={self.min_days}-{self.max_days}, rate={self.daily_rate})>"

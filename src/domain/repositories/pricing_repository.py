from datetime import datetime
from typing import List, Optional
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.pricing import PricingTier


class PricingRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, tier_id: str) -> Optional[PricingTier]:
        stmt = (
            select(PricingTier)
            .options(joinedload(PricingTier.category))
            .where(PricingTier.id == tier_id)
        )
        return self.db.scalars(stmt).first()

    def get_all(self, category_id: Optional[str] = None, active_at: Optional[datetime] = None) -> List[PricingTier]:
        stmt = (
            select(PricingTier)
            .options(joinedload(PricingTier.category))
            .order_by(PricingTier.category_id, PricingTier.min_days, PricingTier.valid_from.desc())
        )
        if category_id:
            stmt = stmt.where(PricingTier.category_id == category_id)
        if active_at is not None:
            stmt = stmt.where(
                and_(
                    PricingTier.valid_from <= active_at,
                    or_(PricingTier.valid_to.is_(None), PricingTier.valid_to >= active_at),
                )
            )
        return list(self.db.scalars(stmt).all())

    def find_applicable(self, category_id: str, billable_days: int, at_time: datetime) -> Optional[PricingTier]:
        stmt = (
            select(PricingTier)
            .where(
                PricingTier.category_id == category_id,
                PricingTier.valid_from <= at_time,
                or_(PricingTier.valid_to.is_(None), PricingTier.valid_to >= at_time),
                PricingTier.min_days <= billable_days,
                or_(PricingTier.max_days.is_(None), PricingTier.max_days >= billable_days),
            )
            .order_by(PricingTier.valid_from.desc(), PricingTier.min_days.desc())
        )
        return self.db.scalars(stmt).first()

    def create(self, tier: PricingTier) -> PricingTier:
        self.db.add(tier)
        self.db.commit()
        self.db.refresh(tier)
        return self.get_by_id(tier.id) or tier

    def update(self, tier: PricingTier) -> PricingTier:
        self.db.commit()
        self.db.refresh(tier)
        return self.get_by_id(tier.id) or tier

import math
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from src.domain.exceptions import NotFoundError, ValidationError
from src.domain.models.pricing import PricingTier
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.repositories.pricing_repository import PricingRepository
from src.domain.time_utils import normalize_utc, utc_now
from src.application.dtos import PricingTierCreateInput


class PricingService:
    def __init__(self, db: Session):
        self.pricing_repo = PricingRepository(db)
        self.category_repo = CategoryRepository(db)

    def get_all(self, category_id: Optional[str] = None, active_only: bool = False) -> List[PricingTier]:
        active_at = utc_now() if active_only else None
        return self.pricing_repo.get_all(category_id=category_id, active_at=active_at)

    def create_tier(self, data: PricingTierCreateInput) -> PricingTier:
        category = self.category_repo.get_by_id(data.category_id)
        if not category:
            raise NotFoundError(f"Kategorie s ID '{data.category_id}' neexistuje.")
        if data.min_days < 1:
            raise ValidationError("Minimální počet dní musí být alespoň 1.")
        if data.max_days is not None and data.max_days < data.min_days:
            raise ValidationError("Maximální počet dní nemůže být menší než minimální.")
        if data.daily_rate < 0 or data.late_penalty_per_day < 0:
            raise ValidationError("Sazby nesmí být záporné.")

        valid_from = normalize_utc(data.valid_from) or utc_now()
        valid_to = normalize_utc(data.valid_to)
        if valid_to is not None and valid_to <= valid_from:
            raise ValidationError("Datum konce platnosti musí být po datu začátku platnosti.")

        # Uzavřeme předchozí otevřenou sazbu se stejným rozsahem dní, pokud navazuje nový ceník (DEC-05)
        existing_active = self.pricing_repo.get_all(category_id=data.category_id, active_at=valid_from)
        for old_tier in existing_active:
            if old_tier.min_days == data.min_days and old_tier.max_days == data.max_days and old_tier.valid_to is None:
                old_tier.valid_to = valid_from - timedelta(seconds=1)
                self.pricing_repo.update(old_tier)

        tier = PricingTier(
            category_id=data.category_id,
            min_days=data.min_days,
            max_days=data.max_days,
            daily_rate=data.daily_rate,
            late_penalty_per_day=data.late_penalty_per_day,
            valid_from=valid_from,
            valid_to=valid_to,
        )
        return self.pricing_repo.create(tier)

    @staticmethod
    def calculate_billable_days(start_dt: datetime, end_dt: datetime) -> int:
        """
        Výpočet účtovaných dní podle obchodního pravidla:
        - Standardně každý započatý 24h den (min. 1 den).
        - Víkendové pravidlo: výpůjčka od pátku odpoledne (>= 12:00) do neděle (nebo pondělí do 09:30)
          se počítá jako 2 dny.
        """
        start = normalize_utc(start_dt)
        end = normalize_utc(end_dt)
        assert start is not None and end is not None
        if end <= start:
            raise ValidationError("Datum ukončení musí být po datu zahájení.")

        total_seconds = (end - start).total_seconds()
        # Víkendový tarif: pátek od 12:00 -> návrat do neděle 23:59:59 nebo pondělí před 09:30
        if start.weekday() == 4 and start.hour >= 12:
            days_diff = (end.date() - start.date()).days
            is_weekend_return = (days_diff in (1, 2)) or (days_diff == 3 and end.hour < 10 and end.minute <= 30)
            if is_weekend_return and total_seconds <= 70 * 3600:
                return 2

        return max(1, math.ceil(total_seconds / 86400))

    def get_applicable_rates(
        self,
        category_id: str,
        billable_days: int,
        at_time: Optional[datetime] = None,
    ) -> Tuple[Decimal, Decimal]:
        ref_time = normalize_utc(at_time) or utc_now()
        tier = self.pricing_repo.find_applicable(category_id, billable_days, ref_time)
        if not tier:
            raise ValidationError(
                f"Pro kategorii '{category_id}' a {billable_days} dní nebyl k datu {ref_time.isoformat()} nalezen platný ceník."
            )
        return Decimal(tier.daily_rate), Decimal(tier.late_penalty_per_day)

    @staticmethod
    def calculate_late_penalty(
        expected_returned_at: datetime,
        actual_returned_at: datetime,
        late_penalty_per_day: Decimal,
    ) -> Tuple[int, Decimal]:
        expected = normalize_utc(expected_returned_at)
        actual = normalize_utc(actual_returned_at)
        assert expected is not None and actual is not None
        if actual <= expected:
            return 0, Decimal("0.00")
        overdue_seconds = (actual - expected).total_seconds()
        overdue_days = max(1, math.ceil(overdue_seconds / 86400))
        penalty = (Decimal(overdue_days) * Decimal(late_penalty_per_day)).quantize(Decimal("0.01"))
        return overdue_days, penalty

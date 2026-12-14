from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from src.domain.repositories.equipment_repository import EquipmentRepository
from src.domain.repositories.rental_repository import RentalRepository
from src.domain.time_utils import normalize_utc, utc_now
from src.application.services.pricing_service import PricingService
from src.application.services.service_service import ServiceRecordService


class ReportService:
    """Manažerské přehledy: co je venku, co je po termínu, vytíženost kusů, aktivní servis."""

    def __init__(self, db: Session):
        self.db = db
        self.rental_repo = RentalRepository(db)
        self.equipment_repo = EquipmentRepository(db)
        self.service_service = ServiceRecordService(db)

    def get_currently_out(self, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        ref = normalize_utc(now) or utc_now()
        issued = self.rental_repo.get_issued_items()
        result: List[Dict[str, Any]] = []
        for ri in issued:
            expected = normalize_utc(ri.expected_returned_at) or ref
            overdue_days, accrued_penalty = PricingService.calculate_late_penalty(
                expected, ref, Decimal(ri.late_penalty_rate_snapshot)
            )
            result.append(
                {
                    "rental_item_id": ri.id,
                    "rental_id": ri.rental_id,
                    "rental_number": ri.rental.rental_number,
                    "customer_id": ri.rental.customer_id,
                    "customer_name": ri.rental.customer.full_name if ri.rental.customer else "",
                    "customer_phone": ri.rental.customer.phone if ri.rental.customer else "",
                    "equipment_item_id": ri.equipment_item_id,
                    "inventory_number": ri.equipment_item.inventory_number,
                    "category_name": ri.equipment_item.category.name if ri.equipment_item.category else "",
                    "size_value": ri.equipment_item.size_value,
                    "picked_up_at": ri.picked_up_at,
                    "expected_returned_at": ri.expected_returned_at,
                    "is_overdue": ref > expected,
                    "overdue_days": overdue_days,
                    "accrued_penalty": accrued_penalty,
                }
            )
        return result

    def get_overdue(self, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        return [row for row in self.get_currently_out(now=now) if row["is_overdue"]]

    def get_equipment_utilization(self) -> List[Dict[str, Any]]:
        all_items = self.equipment_repo.get_all(limit=1000)
        all_rental_items = self.rental_repo.get_all_rental_items()

        stats_map: Dict[str, Dict[str, Any]] = {}
        for item in all_items:
            stats_map[item.id] = {
                "equipment_item_id": item.id,
                "inventory_number": item.inventory_number,
                "category_name": item.category.name if item.category else "",
                "size_value": item.size_value,
                "wear_status": item.wear_status,
                "current_state": item.current_state,
                "rental_count": 0,
                "total_billable_days": 0,
                "total_revenue": Decimal("0.00"),
                "damage_count": 0,
            }

        for ri in all_rental_items:
            entry = stats_map.get(ri.equipment_item_id)
            if not entry:
                continue
            entry["rental_count"] += 1
            entry["total_billable_days"] += ri.billable_days_snapshot
            entry["total_revenue"] += Decimal(ri.item_price_snapshot) + Decimal(ri.penalty_amount)
            if ri.damage_record is not None:
                entry["damage_count"] += 1

        return sorted(
            stats_map.values(),
            key=lambda x: (-x["rental_count"], -x["total_billable_days"], x["inventory_number"]),
        )

    def get_summary(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        out = self.get_currently_out(now=now)
        overdue = [row for row in out if row["is_overdue"]]
        in_service = self.service_service.get_active_overview(now=now)
        utilization = self.get_equipment_utilization()
        return {
            "currently_out_count": len(out),
            "overdue_count": len(overdue),
            "in_service_count": len(in_service),
            "currently_out": out,
            "overdue": overdue,
            "in_service": in_service,
            "utilization": utilization,
        }

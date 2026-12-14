from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from src.domain.exceptions import ConflictError, NotFoundError, ValidationError
from src.domain.models.service_record import ServiceRecord
from src.domain.repositories.equipment_repository import EquipmentRepository
from src.domain.repositories.rental_repository import RentalRepository
from src.domain.repositories.service_record_repository import ServiceRecordRepository
from src.domain.time_utils import normalize_utc, utc_now
from src.application.dtos import ServiceCompleteInput, ServiceCreateInput

VALID_SERVICE_TYPES = {
    "EDGE_SHARPENING",
    "WAXING",
    "BASE_REPAIR",
    "BINDING_CHECK",
    "GENERAL_MAINTENANCE",
}
VALID_SERVICE_STATUS = {"PLANNED", "IN_PROGRESS", "COMPLETED"}


class ServiceRecordService:
    def __init__(self, db: Session):
        self.db = db
        self.service_repo = ServiceRecordRepository(db)
        self.equipment_repo = EquipmentRepository(db)
        self.rental_repo = RentalRepository(db)

    def get_all(self, status: Optional[str] = None, equipment_item_id: Optional[str] = None) -> List[ServiceRecord]:
        return self.service_repo.get_all(status=status, equipment_item_id=equipment_item_id)

    def get_by_id(self, record_id: str) -> ServiceRecord:
        record = self.service_repo.get_by_id(record_id)
        if not record:
            raise NotFoundError(f"Servisní záznam s ID '{record_id}' nebyl nalezen.")
        return record

    def create(self, data: ServiceCreateInput) -> ServiceRecord:
        item = self.equipment_repo.get_by_id(data.equipment_item_id)
        if not item:
            raise NotFoundError(f"Kus vybavení '{data.equipment_item_id}' nebyl nalezen.")

        stype = data.service_type.upper()
        if stype not in VALID_SERVICE_TYPES:
            raise ValidationError(f"Neplatný typ servisu '{data.service_type}'.")

        sstatus = data.status.upper()
        if sstatus not in ("PLANNED", "IN_PROGRESS"):
            raise ValidationError("Nový servis může být pouze ve stavu PLANNED nebo IN_PROGRESS.")

        if item.current_state == "RETIRED":
            raise ValidationError("Vyřazený kus nelze poslat do servisu.")

        if sstatus == "IN_PROGRESS":
            issued = [ri for ri in self.rental_repo.get_issued_items() if ri.equipment_item_id == item.id]
            if issued or item.current_state == "RENTED":
                raise ConflictError(
                    f"Kus {item.inventory_number} je právě vypůjčen zákazníkovi, nelze zahájit okamžitý servis."
                )
            item.current_state = "IN_SERVICE"

        started_at = normalize_utc(data.started_at) or utc_now()
        planned_finish = normalize_utc(data.planned_finish_at)
        if planned_finish is not None and planned_finish <= started_at:
            raise ValidationError("Plánované dokončení servisu musí být po jeho zahájení.")

        record = ServiceRecord(
            equipment_item_id=item.id,
            service_type=stype,
            status=sstatus,
            started_at=started_at,
            planned_finish_at=planned_finish,
            description=data.description.strip(),
            cost=Decimal(data.cost).quantize(Decimal("0.01")),
        )
        return self.service_repo.create(record)

    def complete(self, record_id: str, data: ServiceCompleteInput) -> ServiceRecord:
        record = self.get_by_id(record_id)
        if record.status == "COMPLETED":
            raise ValidationError("Tento servisní záznam je již dokončen.")

        finished_at = normalize_utc(data.finished_at) or utc_now()
        if finished_at < normalize_utc(record.started_at):
            raise ValidationError("Datum dokončení servisu nemůže předcházet jeho zahájení.")

        record.status = "COMPLETED"
        record.finished_at = finished_at
        if data.cost is not None:
            if data.cost < 0:
                raise ValidationError("Cena servisu nemůže být záporná.")
            record.cost = Decimal(data.cost).quantize(Decimal("0.01"))
        if data.description is not None:
            record.description = data.description.strip()

        item = self.equipment_repo.get_by_id(record.equipment_item_id)
        if item and item.current_state == "IN_SERVICE":
            other_active = [
                s
                for s in self.service_repo.get_active_or_planned(equipment_item_id=item.id)
                if s.id != record.id and s.status == "IN_PROGRESS"
            ]
            if not other_active:
                item.current_state = "AVAILABLE"
                if item.wear_status == "DAMAGED":
                    item.wear_status = "GOOD"

        return self.service_repo.update(record)

    def get_active_overview(self, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """Přehled, co je zrovna v servisu a jak dlouho."""
        ref = normalize_utc(now) or utc_now()
        active = self.service_repo.get_all(status="IN_PROGRESS")
        result = []
        for srv in active:
            started = normalize_utc(srv.started_at) or ref
            elapsed_hours = max(0.0, (ref - started).total_seconds() / 3600.0)
            result.append(
                {
                    "id": srv.id,
                    "equipment_item_id": srv.equipment_item_id,
                    "inventory_number": srv.equipment_item.inventory_number if srv.equipment_item else "",
                    "category_name": (
                        srv.equipment_item.category.name
                        if srv.equipment_item and srv.equipment_item.category
                        else ""
                    ),
                    "size_value": srv.equipment_item.size_value if srv.equipment_item else "",
                    "service_type": srv.service_type,
                    "status": srv.status,
                    "started_at": srv.started_at,
                    "planned_finish_at": srv.planned_finish_at,
                    "elapsed_hours": round(elapsed_hours, 1),
                    "elapsed_days": round(elapsed_hours / 24.0, 2),
                    "description": srv.description,
                }
            )
        return result

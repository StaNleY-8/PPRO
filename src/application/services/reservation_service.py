from datetime import datetime
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from src.domain.exceptions import ConflictError, NotFoundError, ValidationError
from src.domain.models.reservation import Reservation, ReservationItem
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.repositories.customer_repository import CustomerRepository
from src.domain.repositories.equipment_repository import EquipmentRepository
from src.domain.repositories.reservation_repository import ReservationRepository
from src.domain.time_utils import normalize_utc, utc_now
from src.application.dtos import ReservationCreateInput
from src.application.services.availability_service import AvailabilityService
from src.application.services.pricing_service import PricingService


class ReservationService:
    def __init__(self, db: Session):
        self.db = db
        self.reservation_repo = ReservationRepository(db)
        self.customer_repo = CustomerRepository(db)
        self.category_repo = CategoryRepository(db)
        self.equipment_repo = EquipmentRepository(db)
        self.availability_service = AvailabilityService(db)
        self.pricing_service = PricingService(db)

    def refresh_expirations(self, now: Optional[datetime] = None) -> int:
        """
        DEC-02: Po vypršení limitního času (výchozí 10:00) rezervaci automaticky nemaže,
        ale přepne do stavu EXPIRED_PENDING_RELEASE pro obsluhu na dispečinku.
        """
        ref = normalize_utc(now) or utc_now()
        active_list = self.reservation_repo.get_all(status="ACTIVE")
        updated = 0
        for res in active_list:
            hold = normalize_utc(res.hold_until)
            if hold is not None and hold < ref:
                res.status = "EXPIRED_PENDING_RELEASE"
                updated += 1
        if updated:
            self.db.commit()
        return updated

    def get_all(self, status: Optional[str] = None, customer_id: Optional[str] = None, now: Optional[datetime] = None) -> List[Reservation]:
        self.refresh_expirations(now=now)
        return self.reservation_repo.get_all(status=status, customer_id=customer_id)

    def get_by_id(self, reservation_id: str, now: Optional[datetime] = None) -> Reservation:
        self.refresh_expirations(now=now)
        res = self.reservation_repo.get_by_id(reservation_id)
        if not res:
            raise NotFoundError(f"Rezervace s ID '{reservation_id}' nebyla nalezena.")
        return res

    def create(self, data: ReservationCreateInput, now: Optional[datetime] = None) -> Reservation:
        ref_now = normalize_utc(now) or utc_now()
        self.refresh_expirations(now=ref_now)

        customer = self.customer_repo.get_by_id(data.customer_id)
        if not customer or not customer.is_active:
            raise ValidationError("Zákazník neexistuje nebo není aktivní.")

        start = normalize_utc(data.reserved_from)
        end = normalize_utc(data.reserved_to)
        assert start is not None and end is not None
        if end <= start:
            raise ValidationError("Datum konce rezervace musí být po datu začátku.")
        if not data.items:
            raise ValidationError("Rezervace musí obsahovat alespoň jednu položku.")

        # Výchozí hold_until podle DEC-02: den zahájení v 10:00 (nebo start, pokud je odpoledne)
        if data.hold_until is not None:
            hold_until = normalize_utc(data.hold_until)
            assert hold_until is not None
        else:
            ten_am = datetime(start.year, start.month, start.day, 10, 0, 0)
            hold_until = ten_am if start <= ten_am else start

        billable_days = self.pricing_service.calculate_billable_days(start, end)

        # Kontrola všech řádků a seskupení typových požadavků podle kategorie pro ověření kapacity
        extra_by_cat: Dict[str, List[Tuple[str, float, int]]] = {}
        assigned_ids: set[str] = set()
        line_snapshots: List[Tuple[str, str, float, int, Optional[str], object, object]] = []

        for line in data.items:
            if line.quantity < 1:
                raise ValidationError("Množství v rezervaci musí být alespoň 1.")
            cat = self.category_repo.get_by_id(line.category_id)
            if not cat:
                raise ValidationError(f"Kategorie '{line.category_id}' neexistuje.")

            daily_rate, late_penalty = self.pricing_service.get_applicable_rates(
                line.category_id, billable_days, at_time=ref_now
            )

            if line.assigned_equipment_item_id:
                if line.quantity != 1:
                    raise ValidationError("Rezervace konkrétního kusu musí mít množství 1.")
                item = self.equipment_repo.get_by_id(line.assigned_equipment_item_id)
                if not item or item.category_id != line.category_id:
                    raise ValidationError("Zadaný konkrétní kus neexistuje nebo nepatří do zvolené kategorie.")
                if item.id in assigned_ids:
                    raise ConflictError(f"Kus {item.inventory_number} je v rezervaci uveden vícekrát.")
                conflicts = self.availability_service.get_item_conflicts(item, start, end, now=ref_now)
                if conflicts:
                    raise ConflictError("; ".join(conflicts))
                assigned_ids.add(item.id)
            else:
                extra_by_cat.setdefault(line.category_id, []).append(
                    (line.requested_size, line.size_tolerance, line.quantity)
                )

            line_snapshots.append(
                (
                    line.category_id,
                    line.requested_size.strip(),
                    line.size_tolerance,
                    line.quantity,
                    line.assigned_equipment_item_id,
                    daily_rate,
                    late_penalty,
                )
            )

        # Kontrola typové kapacity včetně odečtení nově konkrétně přiřazených kusů
        cats_to_check = set(extra_by_cat.keys())
        for item_id in assigned_ids:
            it = self.equipment_repo.get_by_id(item_id)
            if it:
                cats_to_check.add(it.category_id)

        for cat_id in cats_to_check:
            ok, _ = self.availability_service.verify_category_capacity(
                category_id=cat_id,
                start_dt=start,
                end_dt=end,
                extra_requests=extra_by_cat.get(cat_id, []),
                exclude_item_ids=assigned_ids,
                now=ref_now,
            )
            if not ok:
                cat = self.category_repo.get_by_id(cat_id)
                cat_name = cat.name if cat else cat_id
                raise ConflictError(
                    f"Nedostatečná volná kapacita v kategorii '{cat_name}' pro zadaný termín a velikost."
                )

        seq = self.reservation_repo.count_all() + 1
        res_number = f"RES-{ref_now.year}-{seq:04d}"
        while self.reservation_repo.get_by_number(res_number):
            seq += 1
            res_number = f"RES-{ref_now.year}-{seq:04d}"

        reservation = Reservation(
            reservation_number=res_number,
            customer_id=data.customer_id,
            reserved_from=start,
            reserved_to=end,
            hold_until=hold_until,
            status="ACTIVE",
            notes=data.notes.strip(),
        )
        for cat_id, req_size, tol, qty, assigned_id, rate, penalty in line_snapshots:
            reservation.items.append(
                ReservationItem(
                    category_id=cat_id,
                    requested_size=req_size,
                    size_tolerance=tol,
                    quantity=qty,
                    daily_rate_snapshot=rate,
                    late_penalty_rate_snapshot=penalty,
                    assigned_equipment_item_id=assigned_id,
                )
            )

        return self.reservation_repo.create(reservation)

    def extend_hold(self, reservation_id: str, new_hold_until: datetime) -> Reservation:
        res = self.get_by_id(reservation_id)
        if res.status not in ("ACTIVE", "EXPIRED_PENDING_RELEASE"):
            raise ValidationError(f"Rezervaci ve stavu '{res.status}' nelze prodloužit.")
        new_hold = normalize_utc(new_hold_until)
        assert new_hold is not None
        res.hold_until = new_hold
        res.status = "ACTIVE"
        return self.reservation_repo.update(res)

    def release_expired(self, reservation_id: str) -> Reservation:
        res = self.get_by_id(reservation_id)
        if res.status not in ("ACTIVE", "EXPIRED_PENDING_RELEASE"):
            raise ValidationError(f"Rezervaci ve stavu '{res.status}' nelze uvolnit.")
        res.status = "RELEASED"
        return self.reservation_repo.update(res)

    def cancel(self, reservation_id: str) -> Reservation:
        res = self.get_by_id(reservation_id)
        if res.status == "CONVERTED":
            raise ValidationError("Již vydanou rezervaci nelze zrušit.")
        res.status = "CANCELLED"
        return self.reservation_repo.update(res)

    def suggest_items(self, reservation_id: str) -> List[dict]:
        """Doporučí konkrétní volné kusy podle DEC-01 (rotace opotřebení) pro výdej u pultu."""
        res = self.get_by_id(reservation_id)
        suggestions = []
        used_ids: set[str] = set()

        for line in res.items:
            if line.assigned_equipment_item_id:
                item = self.equipment_repo.get_by_id(line.assigned_equipment_item_id)
                suggestions.append(
                    {
                        "reservation_item_id": line.id,
                        "category_id": line.category_id,
                        "requested_size": line.requested_size,
                        "quantity": line.quantity,
                        "suggested_items": [item] if item else [],
                    }
                )
                if item:
                    used_ids.add(item.id)
                continue

            avail = self.availability_service.get_available_items_in_window(
                category_id=line.category_id,
                start_dt=res.reserved_from,
                end_dt=res.reserved_to,
                exclude_reservation_id=res.id,
                exclude_item_ids=used_ids,
            )
            matching = [
                it
                for it in avail
                if self.availability_service.item_matches_request(
                    it, line.category_id, line.requested_size, line.size_tolerance
                )
            ]
            sorted_matching = self.availability_service.sort_by_wear_rotation(matching)
            chosen = sorted_matching[: line.quantity]
            for ch in chosen:
                used_ids.add(ch.id)
            suggestions.append(
                {
                    "reservation_item_id": line.id,
                    "category_id": line.category_id,
                    "requested_size": line.requested_size,
                    "quantity": line.quantity,
                    "suggested_items": chosen,
                }
            )
        return suggestions

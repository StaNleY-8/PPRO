from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from src.domain.exceptions import ConflictError, NotFoundError, ValidationError
from src.domain.models.damage_record import DamageRecord
from src.domain.models.equipment import EquipmentItem
from src.domain.models.rental import Rental, RentalItem
from src.domain.models.reservation import Reservation
from src.domain.models.service_record import ServiceRecord
from src.domain.repositories.customer_repository import CustomerRepository
from src.domain.repositories.damage_record_repository import DamageRecordRepository
from src.domain.repositories.equipment_repository import EquipmentRepository
from src.domain.repositories.rental_repository import RentalRepository
from src.domain.repositories.reservation_repository import ReservationRepository
from src.domain.repositories.service_record_repository import ServiceRecordRepository
from src.domain.time_utils import normalize_utc, utc_now
from src.application.dtos import RentalCreateInput, RentalReturnInput
from src.application.services.availability_service import AvailabilityService
from src.application.services.pricing_service import PricingService

VALID_SEVERITIES = {"MINOR", "MODERATE", "SEVERE", "TOTAL_LOSS"}


class RentalService:
    def __init__(self, db: Session):
        self.db = db
        self.rental_repo = RentalRepository(db)
        self.customer_repo = CustomerRepository(db)
        self.equipment_repo = EquipmentRepository(db)
        self.reservation_repo = ReservationRepository(db)
        self.service_repo = ServiceRecordRepository(db)
        self.damage_repo = DamageRecordRepository(db)
        self.availability_service = AvailabilityService(db)
        self.pricing_service = PricingService(db)

    def get_all(self, status: Optional[str] = None, customer_id: Optional[str] = None) -> List[Rental]:
        return self.rental_repo.get_all(status=status, customer_id=customer_id)

    def get_by_id(self, rental_id: str) -> Rental:
        rental = self.rental_repo.get_by_id(rental_id)
        if not rental:
            raise NotFoundError(f"Výpůjčka s ID '{rental_id}' nebyla nalezena.")
        return rental

    def create(self, data: RentalCreateInput, now: Optional[datetime] = None) -> Rental:
        ref_now = normalize_utc(now) or utc_now()
        customer = self.customer_repo.get_by_id(data.customer_id)
        if not customer or not customer.is_active:
            raise ValidationError("Zákazník neexistuje nebo není aktivní.")

        start = normalize_utc(data.rented_from)
        end = normalize_utc(data.expected_return_at)
        assert start is not None and end is not None
        if end <= start:
            raise ValidationError("Plánovaný termín vrácení musí být po začátku výpůjčky.")
        if not data.equipment_item_ids:
            raise ValidationError("Výpůjčka musí obsahovat alespoň jeden kus vybavení.")
        if len(set(data.equipment_item_ids)) != len(data.equipment_item_ids):
            raise ValidationError("Tentýž kus nemůže být ve výpůjčce uveden dvakrát.")
        if data.deposit_amount < 0 or data.discount_amount < 0:
            raise ValidationError("Kauce ani sleva nemohou být záporné.")

        reservation: Optional[Reservation] = None
        if data.reservation_id:
            reservation = self.reservation_repo.get_by_id(data.reservation_id)
            if not reservation:
                raise NotFoundError(f"Rezervace s ID '{data.reservation_id}' nebyla nalezena.")
            if reservation.status not in ("ACTIVE", "EXPIRED_PENDING_RELEASE"):
                raise ValidationError(f"Rezervaci ve stavu '{reservation.status}' nelze vydat.")

        billable_days = self.pricing_service.calculate_billable_days(start, end)
        items_to_rent: List[EquipmentItem] = []
        affected_categories: set[str] = set()

        # 1. Ověření dostupnosti každého konkrétního kusu (zákaz kolizí + blokace servisem)
        for item_id in data.equipment_item_ids:
            item = self.equipment_repo.get_by_id(item_id)
            if not item:
                raise NotFoundError(f"Kus vybavení s ID '{item_id}' nebyl nalezen.")
            conflicts = self.availability_service.get_item_conflicts(
                item,
                start,
                end,
                exclude_reservation_id=reservation.id if reservation else None,
                now=ref_now,
            )
            if conflicts:
                raise ConflictError("; ".join(conflicts))
            items_to_rent.append(item)
            affected_categories.add(item.category_id)

        # 2. Ověření, že vydání těchto kusů neporuší jiné existující typové rezervace v okně [start, end)
        rented_ids_set = set(data.equipment_item_ids)
        for cat_id in affected_categories:
            ok, _ = self.availability_service.verify_category_capacity(
                category_id=cat_id,
                start_dt=start,
                end_dt=end,
                exclude_reservation_id=reservation.id if reservation else None,
                exclude_item_ids=rented_ids_set,
                now=ref_now,
            )
            if not ok:
                raise ConflictError(
                    "Vydáním vybraných kusů by došlo ke kolizi s již potvrzenou rezervací jiné zakázky."
                )

        # 3. Výpočet cen a cenový snapshot (DEC-05)
        # Pokud převádíme rezervaci, zachováme sjednané sazby z rezervace pro příslušnou kategorii
        res_rates_by_cat: Dict[str, tuple[Decimal, Decimal]] = {}
        if reservation:
            for rline in reservation.items:
                res_rates_by_cat[rline.category_id] = (
                    Decimal(rline.daily_rate_snapshot),
                    Decimal(rline.late_penalty_rate_snapshot),
                )

        seq = self.rental_repo.count_all() + 1
        rental_number = f"VYP-{ref_now.year}-{seq:04d}"
        while self.rental_repo.get_by_number(rental_number):
            seq += 1
            rental_number = f"VYP-{ref_now.year}-{seq:04d}"

        deposit_status = "HELD" if data.deposit_amount > 0 else "NOT_REQUIRED"
        rental = Rental(
            rental_number=rental_number,
            customer_id=data.customer_id,
            reservation_id=reservation.id if reservation else None,
            status="OPEN",
            rented_from=start,
            expected_return_at=end,
            deposit_amount=Decimal(data.deposit_amount).quantize(Decimal("0.01")),
            deposit_status=deposit_status,
            deposit_refunded_amount=Decimal("0.00"),
            discount_amount=Decimal(data.discount_amount).quantize(Decimal("0.01")),
            billable_days=billable_days,
            notes=data.notes.strip(),
        )

        base_price = Decimal("0.00")
        for item in items_to_rent:
            if item.category_id in res_rates_by_cat:
                daily_rate, late_penalty_rate = res_rates_by_cat[item.category_id]
            else:
                daily_rate, late_penalty_rate = self.pricing_service.get_applicable_rates(
                    item.category_id, billable_days, at_time=ref_now
                )

            item_price = (daily_rate * Decimal(billable_days)).quantize(Decimal("0.01"))
            base_price += item_price

            rental.items.append(
                RentalItem(
                    equipment_item_id=item.id,
                    picked_up_at=start,
                    expected_returned_at=end,
                    daily_rate_snapshot=daily_rate,
                    late_penalty_rate_snapshot=late_penalty_rate,
                    billable_days_snapshot=billable_days,
                    item_price_snapshot=item_price,
                    penalty_amount=Decimal("0.00"),
                    status="ISSUED",
                )
            )
            item.current_state = "RENTED"

        if rental.discount_amount > base_price:
            raise ValidationError("Sleva nemůže převýšit základní cenu výpůjčky.")

        rental.base_price = base_price.quantize(Decimal("0.01"))
        rental.final_total_price = (rental.base_price - rental.discount_amount).quantize(Decimal("0.01"))

        if reservation:
            reservation.status = "CONVERTED"

        return self.rental_repo.create(rental)

    def return_items(self, rental_id: str, data: RentalReturnInput) -> Rental:
        """
        Vrácení výpůjčky včetně částečného vrácení (DEC-04) a evidence poškození (DEC-03).
        Penále se počítá přísně po jednotlivých opožděných kusech.
        """
        rental = self.get_by_id(rental_id)
        if rental.status in ("RETURNED", "CANCELLED"):
            raise ValidationError(f"Výpůjčku ve stavu '{rental.status}' nelze dále vracet.")
        if not data.items:
            raise ValidationError("Je nutné zadat alespoň jednu položku k vrácení.")

        returned_at = normalize_utc(data.returned_at) or utc_now()
        items_by_id = {ri.id: ri for ri in rental.items}

        # Zbývající držená kauce k případnému stržení škody (DEC-03)
        remaining_deposit = max(
            Decimal("0.00"),
            Decimal(rental.deposit_amount) - Decimal(rental.total_damage_fee) - Decimal(rental.deposit_refunded_amount),
        )

        for ret in data.items:
            ri = items_by_id.get(ret.rental_item_id)
            if not ri:
                raise NotFoundError(f"Položka výpůjčky '{ret.rental_item_id}' v této výpůjčce neexistuje.")
            if ri.status != "ISSUED":
                raise ValidationError(f"Položka '{ret.rental_item_id}' již byla vrácena (stav {ri.status}).")
            if returned_at < normalize_utc(ri.picked_up_at):
                raise ValidationError("Datum vrácení nemůže být před datem výdeje.")

            ri.actual_returned_at = returned_at

            # DEC-04: penále za každý započatý den prodlení pouze za tento konkrétní kus
            _, penalty = self.pricing_service.calculate_late_penalty(
                ri.expected_returned_at, returned_at, Decimal(ri.late_penalty_rate_snapshot)
            )
            ri.penalty_amount = penalty

            eq_item = self.equipment_repo.get_by_id(ri.equipment_item_id)
            assert eq_item is not None

            if ret.damage is not None:
                severity = ret.damage.severity.upper()
                if severity not in VALID_SEVERITIES:
                    raise ValidationError(f"Neplatná závažnost poškození '{ret.damage.severity}'.")
                if ret.damage.damage_fee < 0:
                    raise ValidationError("Náhrada škody nemůže být záporná.")

                fee = Decimal(ret.damage.damage_fee).quantize(Decimal("0.01"))
                deducted = min(remaining_deposit, fee).quantize(Decimal("0.01"))
                remaining_deposit -= deducted

                # DEC-03: automaticky vytvořit servisní odstávku a přepnout kus do IN_SERVICE
                auto_srv = ServiceRecord(
                    equipment_item_id=eq_item.id,
                    service_type=ret.damage.service_type,
                    status="IN_PROGRESS",
                    started_at=returned_at,
                    description=f"Auto-servis po škodní události ({rental.rental_number}): {ret.damage.description}",
                    cost=Decimal("0.00"),
                )
                self.db.add(auto_srv)
                self.db.flush()

                dmg = DamageRecord(
                    rental_item_id=ri.id,
                    equipment_item_id=eq_item.id,
                    description=ret.damage.description.strip(),
                    severity=severity,
                    damage_fee=fee,
                    deducted_from_deposit=deducted,
                    auto_service_record_id=auto_srv.id,
                )
                ri.damage_record = dmg
                self.db.add(dmg)

                ri.status = "DAMAGED"
                eq_item.wear_status = "DAMAGED" if severity in ("SEVERE", "TOTAL_LOSS") else "WORN"
                eq_item.current_state = "IN_SERVICE"
            else:
                ri.status = "RETURNED"
                # Pokud nemá jiný aktivní servis, vrátíme do AVAILABLE
                active_srvs = self.service_repo.get_active_or_planned(equipment_item_id=eq_item.id)
                has_in_progress = any(s.status == "IN_PROGRESS" for s in active_srvs)
                eq_item.current_state = "IN_SERVICE" if has_in_progress else "AVAILABLE"

        self.db.flush()

        # Přepočet celkové ceny, penále, škod a stavu výpůjčky
        total_penalty = sum((Decimal(item.penalty_amount) for item in rental.items), Decimal("0.00"))
        total_damage = sum(
            (Decimal(item.damage_record.damage_fee) for item in rental.items if item.damage_record is not None),
            Decimal("0.00"),
        )
        total_deducted = sum(
            (
                Decimal(item.damage_record.deducted_from_deposit)
                for item in rental.items
                if item.damage_record is not None
            ),
            Decimal("0.00"),
        )

        rental.total_penalty = total_penalty.quantize(Decimal("0.01"))
        rental.total_damage_fee = total_damage.quantize(Decimal("0.01"))
        rental.final_total_price = (
            Decimal(rental.base_price) - Decimal(rental.discount_amount) + rental.total_penalty + rental.total_damage_fee
        ).quantize(Decimal("0.01"))

        still_issued = any(item.status == "ISSUED" for item in rental.items)
        if still_issued:
            rental.status = "PARTIALLY_RETURNED"
        else:
            rental.status = "RETURNED"
            rental.closed_at = returned_at
            if rental.deposit_amount > 0:
                refund = max(Decimal("0.00"), Decimal(rental.deposit_amount) - total_deducted).quantize(Decimal("0.01"))
                rental.deposit_refunded_amount = refund
                rental.deposit_status = "REFUNDED" if refund == Decimal(rental.deposit_amount) else "PARTIALLY_REFUNDED"

        return self.rental_repo.update(rental)

    def get_contract_preview(self, rental_id: str) -> Dict[str, Any]:
        """Data pro tisknutelný předávací protokol / smlouvu o výpůjčce."""
        rental = self.get_by_id(rental_id)
        return {
            "rental_number": rental.rental_number,
            "status": rental.status,
            "created_at": rental.created_at,
            "rented_from": rental.rented_from,
            "expected_return_at": rental.expected_return_at,
            "billable_days": rental.billable_days,
            "customer": {
                "full_name": rental.customer.full_name,
                "phone": rental.customer.phone,
                "id_card_number": rental.customer.id_card_number,
            },
            "items": [
                {
                    "inventory_number": ri.equipment_item.inventory_number,
                    "category": ri.equipment_item.category.name if ri.equipment_item.category else "",
                    "size_value": ri.equipment_item.size_value,
                    "wear_status": ri.equipment_item.wear_status,
                    "daily_rate_snapshot": ri.daily_rate_snapshot,
                    "late_penalty_rate_snapshot": ri.late_penalty_rate_snapshot,
                    "item_price_snapshot": ri.item_price_snapshot,
                    "status": ri.status,
                }
                for ri in rental.items
            ],
            "base_price": rental.base_price,
            "discount_amount": rental.discount_amount,
            "total_penalty": rental.total_penalty,
            "total_damage_fee": rental.total_damage_fee,
            "final_total_price": rental.final_total_price,
            "deposit_amount": rental.deposit_amount,
            "deposit_status": rental.deposit_status,
            "deposit_refunded_amount": rental.deposit_refunded_amount,
            "notes": rental.notes,
        }

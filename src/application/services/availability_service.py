import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.equipment import EquipmentItem
from src.domain.models.rental import Rental, RentalItem
from src.domain.models.reservation import Reservation, ReservationItem
from src.domain.models.service_record import ServiceRecord
from src.domain.time_utils import intervals_overlap, normalize_utc, utc_now

FAR_FUTURE = datetime(2099, 12, 31, 23, 59, 59)
WEAR_PRIORITY = {"NEW": 0, "GOOD": 1, "WORN": 2, "DAMAGED": 3}


class AvailabilityService:
    """
    Doménová služba pro kontrolu dostupnosti, prevenci overbookingu,
    blokaci servisem a kapacitní párování typových rezervací (DEC-01).
    """

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def parse_numeric_size(size_value: str) -> Optional[float]:
        match = re.search(r"(\d+(?:[.,]\d+)?)", size_value)
        if not match:
            return None
        return float(match.group(1).replace(",", "."))

    @classmethod
    def item_matches_request(
        cls,
        item: EquipmentItem,
        category_id: str,
        requested_size: str,
        size_tolerance: float = 0.0,
    ) -> bool:
        if item.category_id != category_id:
            return False
        norm_item = " ".join(item.size_value.lower().split())
        norm_req = " ".join(requested_size.lower().split())
        if size_tolerance > 0:
            item_num = cls.parse_numeric_size(item.size_value)
            req_num = cls.parse_numeric_size(requested_size)
            if item_num is not None and req_num is not None:
                return abs(item_num - req_num) <= size_tolerance
        return norm_item == norm_req

    def get_item_conflicts(
        self,
        item: EquipmentItem,
        start_dt: datetime,
        end_dt: datetime,
        exclude_rental_id: Optional[str] = None,
        exclude_reservation_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> List[str]:
        start = normalize_utc(start_dt)
        end = normalize_utc(end_dt)
        ref_now = normalize_utc(now) or utc_now()
        assert start is not None and end is not None
        conflicts: List[str] = []

        if item.current_state == "RETIRED":
            conflicts.append(f"Kus {item.inventory_number} je vyřazen z evidence (RETIRED).")
            return conflicts

        # 1. Servisní odstávky (plánované nebo probíhající)
        services = list(
            self.db.scalars(
                select(ServiceRecord).where(
                    ServiceRecord.equipment_item_id == item.id,
                    ServiceRecord.status.in_(["PLANNED", "IN_PROGRESS"]),
                )
            ).all()
        )
        for srv in services:
            srv_end = normalize_utc(srv.finished_at or srv.planned_finish_at) or FAR_FUTURE
            if intervals_overlap(srv.started_at, srv_end, start, end):
                conflicts.append(
                    f"Kus {item.inventory_number} je blokován servisem ({srv.service_type}, stav {srv.status})."
                )
                break
        else:
            if item.current_state == "IN_SERVICE" and start <= ref_now + timedelta(days=3650):
                conflicts.append(f"Kus {item.inventory_number} je aktuálně ve stavu IN_SERVICE.")

        # 2. Překrývající se aktivní výpůjčky
        rental_items = list(
            self.db.scalars(
                select(RentalItem)
                .join(Rental)
                .options(joinedload(RentalItem.rental))
                .where(
                    RentalItem.equipment_item_id == item.id,
                    RentalItem.status == "ISSUED",
                    Rental.status != "CANCELLED",
                )
            ).all()
        )
        for ri in rental_items:
            if exclude_rental_id and ri.rental_id == exclude_rental_id:
                continue
            effective_end = max(normalize_utc(ri.expected_returned_at) or ref_now, ref_now)
            if intervals_overlap(ri.picked_up_at, effective_end, start, end):
                conflicts.append(
                    f"Kus {item.inventory_number} je vypůjčen ve výpůjčce {ri.rental.rental_number} do {ri.expected_returned_at.isoformat()}."
                )
                break

        # 3. Překrývající se rezervace s konkrétně přiřazeným kusem
        res_items = list(
            self.db.scalars(
                select(ReservationItem)
                .join(Reservation)
                .options(joinedload(ReservationItem.reservation))
                .where(
                    ReservationItem.assigned_equipment_item_id == item.id,
                    Reservation.status.in_(["ACTIVE", "EXPIRED_PENDING_RELEASE"]),
                )
            ).all()
        )
        for res_item in res_items:
            if exclude_reservation_id and res_item.reservation_id == exclude_reservation_id:
                continue
            res = res_item.reservation
            if intervals_overlap(res.reserved_from, res.reserved_to, start, end):
                conflicts.append(
                    f"Kus {item.inventory_number} je již přiřazen v rezervaci {res.reservation_number}."
                )
                break

        return conflicts

    @staticmethod
    def _can_satisfy_demands(demands: List[List[str]]) -> bool:
        """
        Přesné bipartitní párování (Kuhnův algoritmus):
        každému požadovanému kusu přiřadí unikátní vhodný volný fyzický kus.
        """
        match_to_demand: Dict[str, int] = {}

        def dfs(demand_idx: int, visited: Set[str]) -> bool:
            for item_id in demands[demand_idx]:
                if item_id in visited:
                    continue
                visited.add(item_id)
                if item_id not in match_to_demand or dfs(match_to_demand[item_id], visited):
                    match_to_demand[item_id] = demand_idx
                    return True
            return False

        for idx in range(len(demands)):
            if not dfs(idx, set()):
                return False
        return True

    def get_available_items_in_window(
        self,
        category_id: Optional[str],
        start_dt: datetime,
        end_dt: datetime,
        exclude_rental_id: Optional[str] = None,
        exclude_reservation_id: Optional[str] = None,
        exclude_item_ids: Optional[Set[str]] = None,
        now: Optional[datetime] = None,
    ) -> List[EquipmentItem]:
        stmt = select(EquipmentItem).options(joinedload(EquipmentItem.category)).order_by(EquipmentItem.inventory_number)
        if category_id:
            stmt = stmt.where(EquipmentItem.category_id == category_id)
        items = list(self.db.scalars(stmt).all())

        available: List[EquipmentItem] = []
        for item in items:
            if exclude_item_ids and item.id in exclude_item_ids:
                continue
            if not self.get_item_conflicts(
                item,
                start_dt,
                end_dt,
                exclude_rental_id=exclude_rental_id,
                exclude_reservation_id=exclude_reservation_id,
                now=now,
            ):
                available.append(item)
        return available

    def verify_category_capacity(
        self,
        category_id: str,
        start_dt: datetime,
        end_dt: datetime,
        extra_requests: Optional[List[Tuple[str, float, int]]] = None,
        exclude_reservation_id: Optional[str] = None,
        exclude_rental_id: Optional[str] = None,
        exclude_item_ids: Optional[Set[str]] = None,
        now: Optional[datetime] = None,
    ) -> Tuple[bool, List[EquipmentItem]]:
        """
        Ověří, zda v dané kategorii a časovém okně existuje dostatečná kapacita pro všechny
        stávající nepřiřazené rezervace PLUS případné nové požadavky (extra_requests).
        """
        start = normalize_utc(start_dt)
        end = normalize_utc(end_dt)
        assert start is not None and end is not None

        available_items = self.get_available_items_in_window(
            category_id=category_id,
            start_dt=start,
            end_dt=end,
            exclude_rental_id=exclude_rental_id,
            exclude_reservation_id=exclude_reservation_id,
            exclude_item_ids=exclude_item_ids,
            now=now,
        )

        # Všechny existující nepřiřazené typové rezervační položky v téže kategorii překrývající [start, end)
        existing_res_items = list(
            self.db.scalars(
                select(ReservationItem)
                .join(Reservation)
                .options(joinedload(ReservationItem.reservation))
                .where(
                    ReservationItem.category_id == category_id,
                    ReservationItem.assigned_equipment_item_id.is_(None),
                    Reservation.status.in_(["ACTIVE", "EXPIRED_PENDING_RELEASE"]),
                )
            ).all()
        )

        demands: List[List[str]] = []
        for res_item in existing_res_items:
            if exclude_reservation_id and res_item.reservation_id == exclude_reservation_id:
                continue
            res = res_item.reservation
            if intervals_overlap(res.reserved_from, res.reserved_to, start, end):
                candidates = [
                    it.id
                    for it in available_items
                    if self.item_matches_request(it, category_id, res_item.requested_size, res_item.size_tolerance)
                ]
                for _ in range(res_item.quantity):
                    demands.append(candidates)

        for req_size, tolerance, qty in extra_requests or []:
            candidates = [
                it.id
                for it in available_items
                if self.item_matches_request(it, category_id, req_size, tolerance)
            ]
            for _ in range(qty):
                demands.append(candidates)

        # Seřadit požadavky od nejužšího výběru pro zrychlení
        demands.sort(key=len)
        for cands in demands:
            if not cands:
                return False, available_items

        can_match = self._can_satisfy_demands(demands)
        return can_match, available_items

    def sort_by_wear_rotation(self, items: List[EquipmentItem]) -> List[EquipmentItem]:
        """Doporučí nejvhodnější kusy podle stavu opotřebení a počtu dosavadních výpůjček (DEC-01)."""
        usage_counts: Dict[str, int] = {}
        for item in items:
            cnt = len(
                list(
                    self.db.scalars(
                        select(RentalItem.id).where(RentalItem.equipment_item_id == item.id)
                    ).all()
                )
            )
            usage_counts[item.id] = cnt

        return sorted(
            items,
            key=lambda it: (
                WEAR_PRIORITY.get(it.wear_status, 9),
                usage_counts.get(it.id, 0),
                it.inventory_number,
            ),
        )

    def get_dispatch_board(
        self,
        at_time: Optional[datetime] = None,
        window_hours: int = 8,
    ) -> Dict[str, Any]:
        """
        Rychlý přehled „sobota ráno“: pro daný okamžik/okno ukáže,
        které konkrétní kusy jsou ihned volné k výdeji, co je venku a co v servisu.
        """
        ref = normalize_utc(at_time) or utc_now()
        window_end = ref + timedelta(hours=window_hours)

        all_items = list(
            self.db.scalars(
                select(EquipmentItem)
                .options(joinedload(EquipmentItem.category))
                .order_by(EquipmentItem.inventory_number)
            ).all()
        )

        # Spočítat aktuální neobsazené rezervace v tomto okně podle kategorií
        unassigned_res = list(
            self.db.scalars(
                select(ReservationItem)
                .join(Reservation)
                .options(joinedload(ReservationItem.reservation))
                .where(
                    ReservationItem.assigned_equipment_item_id.is_(None),
                    Reservation.status.in_(["ACTIVE", "EXPIRED_PENDING_RELEASE"]),
                )
            ).all()
        )
        overlapping_res_by_cat: Dict[str, int] = {}
        for ri in unassigned_res:
            if intervals_overlap(ri.reservation.reserved_from, ri.reservation.reserved_to, ref, window_end):
                overlapping_res_by_cat[ri.category_id] = overlapping_res_by_cat.get(ri.category_id, 0) + ri.quantity

        board_items: List[Dict[str, Any]] = []
        free_now_count = 0
        for item in all_items:
            conflicts = self.get_item_conflicts(item, ref, window_end, now=ref)
            is_free = len(conflicts) == 0
            if is_free:
                free_now_count += 1
            board_items.append(
                {
                    "id": item.id,
                    "inventory_number": item.inventory_number,
                    "category_id": item.category_id,
                    "category_name": item.category.name if item.category else "",
                    "category_code": item.category.code if item.category else "",
                    "size_value": item.size_value,
                    "wear_status": item.wear_status,
                    "current_state": item.current_state,
                    "is_free_for_dispatch": is_free,
                    "conflicts": conflicts,
                }
            )

        return {
            "reference_time": ref,
            "window_end": window_end,
            "total_items": len(all_items),
            "free_physical_items": free_now_count,
            "unassigned_reservations_in_window": overlapping_res_by_cat,
            "items": board_items,
        }

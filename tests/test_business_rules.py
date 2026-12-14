from datetime import datetime, timedelta
from decimal import Decimal
import pytest

from src.domain.exceptions import ConflictError, ValidationError
from src.application.dtos import (
    DamageReportInput,
    PricingTierCreateInput,
    RentalCreateInput,
    RentalReturnInput,
    ReservationCreateInput,
    ReservationLineInput,
    ReturnItemInput,
    ServiceCompleteInput,
    ServiceCreateInput,
)
from src.application.services.customer_service import CustomerService
from src.application.services.equipment_service import EquipmentService
from src.application.services.pricing_service import PricingService
from src.application.services.rental_service import RentalService
from src.application.services.report_service import ReportService
from src.application.services.reservation_service import ReservationService
from src.application.services.service_service import ServiceRecordService


def test_weekend_pricing_rule_friday_afternoon_counts_as_two_days():
    # Pátek 15:00 až neděle 18:00 (51 hodin) se počítá jako 2 dny (víkendové pravidlo)
    fri_afternoon = datetime(2026, 12, 18, 15, 0)
    sun_evening = datetime(2026, 12, 20, 18, 0)
    assert PricingService.calculate_billable_days(fri_afternoon, sun_evening) == 2

    # Úterý 10:00 až čtvrtek 15:00 (53 hodin) se standardně počítá jako 3 započaté dny
    tue = datetime(2026, 12, 15, 10, 0)
    thu = datetime(2026, 12, 17, 15, 0)
    assert PricingService.calculate_billable_days(tue, thu) == 3


def test_prevent_overlapping_rentals_and_allow_sequential(db_session, sample_catalog):
    rental_svc = RentalService(db_session)
    now = sample_catalog["now"]
    ski_1 = sample_catalog["ski_1"]
    cust_1 = sample_catalog["cust_1"]
    cust_2 = sample_catalog["cust_2"]

    # 1. Výpůjčka ski_1 od t+1d do t+3d
    r1 = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_1.id,
            rented_from=now + timedelta(days=1),
            expected_return_at=now + timedelta(days=3),
            equipment_item_ids=[ski_1.id],
            deposit_amount=Decimal("1000.00"),
        ),
        now=now,
    )
    assert r1.status == "OPEN"

    # 2. Překrývající se výpůjčka téhož kusu musí selhat (ConflictError)
    with pytest.raises(ConflictError):
        rental_svc.create(
            RentalCreateInput(
                customer_id=cust_2.id,
                rented_from=now + timedelta(days=2),
                expected_return_at=now + timedelta(days=4),
                equipment_item_ids=[ski_1.id],
            ),
            now=now,
        )

    # 3. Navazující nepřekrývající se výpůjčka (po vrácení) je povolena
    rental_svc.return_items(
        r1.id,
        RentalReturnInput(
            returned_at=now + timedelta(days=3),
            items=[ReturnItemInput(rental_item_id=r1.items[0].id)],
        ),
    )
    r2 = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_2.id,
            rented_from=now + timedelta(days=3, hours=1),
            expected_return_at=now + timedelta(days=5),
            equipment_item_ids=[ski_1.id],
        ),
        now=now,
    )
    assert r2.status == "OPEN"


def test_type_reservation_capacity_prevents_overbooking_and_suggests_items(db_session, sample_catalog):
    res_svc = ReservationService(db_session)
    rental_svc = RentalService(db_session)
    now = sample_catalog["now"]
    cat_ski = sample_catalog["cat_ski"]
    cust_1 = sample_catalog["cust_1"]
    cust_2 = sample_catalog["cust_2"]

    start = now + timedelta(days=5)
    end = now + timedelta(days=7)

    # Máme 2 páry lyží 170 cm (ski_1 NEW, ski_2 GOOD). Rezervujeme oba po typu.
    res1 = res_svc.create(
        ReservationCreateInput(
            customer_id=cust_1.id,
            reserved_from=start,
            reserved_to=end,
            items=[ReservationLineInput(category_id=cat_ski.id, requested_size="172 cm", size_tolerance=2.0, quantity=2)],
        ),
        now=now,
    )
    assert len(res1.items) == 1

    # 3. kus 170 cm v témže okně už neexistuje -> overbooking musí být odmítnut!
    with pytest.raises(ConflictError):
        res_svc.create(
            ReservationCreateInput(
                customer_id=cust_2.id,
                reserved_from=start + timedelta(hours=2),
                reserved_to=end,
                items=[ReservationLineInput(category_id=cat_ski.id, requested_size="170 cm", size_tolerance=0.0, quantity=1)],
            ),
            now=now,
        )

    # Také přímá výpůjčka ski_1 ve stejném okně nesmí ukrást kapacitu rezervaci res1
    with pytest.raises(ConflictError):
        rental_svc.create(
            RentalCreateInput(
                customer_id=cust_2.id,
                rented_from=start,
                expected_return_at=end,
                equipment_item_ids=[sample_catalog["ski_1"].id],
            ),
            now=now,
        )

    # Doporučení konkrétních kusů pro výdej rezervace res1 (DEC-01)
    suggestions = res_svc.suggest_items(res1.id)
    assert len(suggestions[0]["suggested_items"]) == 2


def test_reservation_expiration_and_manual_release_dec02(db_session, sample_catalog):
    res_svc = ReservationService(db_session)
    cat_ski = sample_catalog["cat_ski"]
    cust_1 = sample_catalog["cust_1"]
    cust_2 = sample_catalog["cust_2"]

    # Rezervace na zítřek od 08:00 (výchozí hold_until bude zítra 10:00)
    tomorrow = (sample_catalog["now"] + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    res = res_svc.create(
        ReservationCreateInput(
            customer_id=cust_1.id,
            reserved_from=tomorrow,
            reserved_to=tomorrow + timedelta(days=2),
            items=[ReservationLineInput(category_id=cat_ski.id, requested_size="170 cm", quantity=2)],
        ),
        now=sample_catalog["now"],
    )
    assert res.hold_until.hour == 10

    # V 10:05 se rezervace přepne na EXPIRED_PENDING_RELEASE (nesmaže se automaticky!)
    at_10_05 = tomorrow.replace(hour=10, minute=5)
    res_checked = res_svc.get_by_id(res.id, now=at_10_05)
    assert res_checked.status == "EXPIRED_PENDING_RELEASE"

    # Dokud ji obsluha neuvolní, kapacita zůstává blokovaná
    with pytest.raises(ConflictError):
        res_svc.create(
            ReservationCreateInput(
                customer_id=cust_2.id,
                reserved_from=tomorrow + timedelta(hours=3),
                reserved_to=tomorrow + timedelta(days=2),
                items=[ReservationLineInput(category_id=cat_ski.id, requested_size="170 cm", quantity=1)],
            ),
            now=at_10_05,
        )

    # Obsluha klikne na "Uvolnit" -> kapacita je okamžitě volná pro dalšího zákazníka
    released = res_svc.release_expired(res.id)
    assert released.status == "RELEASED"
    res_new = res_svc.create(
        ReservationCreateInput(
            customer_id=cust_2.id,
            reserved_from=tomorrow + timedelta(hours=3),
            reserved_to=tomorrow + timedelta(days=2),
            items=[ReservationLineInput(category_id=cat_ski.id, requested_size="170 cm", quantity=1)],
        ),
        now=at_10_05,
    )
    assert res_new.status == "ACTIVE"


def test_service_blocks_rental_and_rented_blocks_service(db_session, sample_catalog):
    srv_svc = ServiceRecordService(db_session)
    rental_svc = RentalService(db_session)
    now = sample_catalog["now"]
    ski_1 = sample_catalog["ski_1"]
    ski_2 = sample_catalog["ski_2"]
    cust_1 = sample_catalog["cust_1"]

    # 1. Kus v servisu nelze půjčit
    srv = srv_svc.create(
        ServiceCreateInput(
            equipment_item_id=ski_1.id,
            service_type="EDGE_SHARPENING",
            status="IN_PROGRESS",
            started_at=now - timedelta(hours=4),
            description="Broušení hran",
        )
    )
    assert len(srv_svc.get_active_overview(now=now)) == 1
    with pytest.raises(ConflictError):
        rental_svc.create(
            RentalCreateInput(
                customer_id=cust_1.id,
                rented_from=now,
                expected_return_at=now + timedelta(days=1),
                equipment_item_ids=[ski_1.id],
            ),
            now=now,
        )

    # Po dokončení servisu je kus opět dostupný
    srv_svc.complete(srv.id, ServiceCompleteInput(finished_at=now))
    rental = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_1.id,
            rented_from=now,
            expected_return_at=now + timedelta(days=1),
            equipment_item_ids=[ski_2.id],
        ),
        now=now,
    )
    assert rental.status == "OPEN"

    # 2. Aktuálně půjčený kus nelze odeslat do okamžitého servisu
    with pytest.raises(ConflictError):
        srv_svc.create(
            ServiceCreateInput(
                equipment_item_id=ski_2.id,
                service_type="WAXING",
                status="IN_PROGRESS",
            )
        )


def test_partial_return_per_item_penalty_and_damage_auto_service(db_session, sample_catalog):
    rental_svc = RentalService(db_session)
    eq_svc = EquipmentService(db_session)
    now = sample_catalog["now"]
    ski_1 = sample_catalog["ski_1"]
    boots_1 = sample_catalog["boots_1"]
    cust_1 = sample_catalog["cust_1"]

    # Výpůjčka lyží (350/den, penále 200/den) + bot (180/den, penále 100/den) na 2 dny, kauce 1000, sleva 60
    start = now
    expected_end = now + timedelta(days=2)
    rental = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_1.id,
            rented_from=start,
            expected_return_at=expected_end,
            equipment_item_ids=[ski_1.id, boots_1.id],
            deposit_amount=Decimal("1000.00"),
            discount_amount=Decimal("60.00"),
        ),
        now=now,
    )
    # 2 * (350 + 180) = 1060 - 60 = 1000
    assert rental.base_price == Decimal("1060.00")
    assert rental.final_total_price == Decimal("1000.00")

    ri_ski = next(i for i in rental.items if i.equipment_item_id == ski_1.id)
    ri_boots = next(i for i in rental.items if i.equipment_item_id == boots_1.id)

    # Částečné vrácení: lyže vráceny včas (bez poškození), boty zůstávají venku
    after_partial = rental_svc.return_items(
        rental.id,
        RentalReturnInput(
            returned_at=expected_end - timedelta(hours=1),
            items=[ReturnItemInput(rental_item_id=ri_ski.id)],
        ),
    )
    assert after_partial.status == "PARTIALLY_RETURNED"
    assert after_partial.total_penalty == Decimal("0.00")
    assert eq_svc.get_by_id(ski_1.id).current_state == "AVAILABLE"
    assert eq_svc.get_by_id(boots_1.id).current_state == "RENTED"

    # Boty vráceny o 25 hodin později (= 2 započaté dny prodlení) s poškozením 400 Kč
    late_return_time = expected_end + timedelta(hours=25)
    after_full = rental_svc.return_items(
        rental.id,
        RentalReturnInput(
            returned_at=late_return_time,
            items=[
                ReturnItemInput(
                    rental_item_id=ri_boots.id,
                    damage=DamageReportInput(
                        description="Prasklá přezka",
                        severity="MODERATE",
                        damage_fee=Decimal("400.00"),
                        service_type="GENERAL_MAINTENANCE",
                    ),
                )
            ],
        ),
    )
    assert after_full.status == "RETURNED"
    # Penále JEN za boty (2 * 100 = 200 Kč), nikoli za lyže vrácené včas!
    assert after_full.total_penalty == Decimal("200.00")
    assert after_full.total_damage_fee == Decimal("400.00")
    # 1060 - 60 + 200 + 400 = 1600
    assert after_full.final_total_price == Decimal("1600.00")
    # Z kauce 1000 Kč strženo 400 Kč -> vráceno 600 Kč
    assert after_full.deposit_refunded_amount == Decimal("600.00")
    assert after_full.deposit_status == "PARTIALLY_REFUNDED"
    # DEC-03: poškozený kus automaticky přešel do IN_SERVICE
    assert eq_svc.get_by_id(boots_1.id).current_state == "IN_SERVICE"


def test_pricing_change_keeps_old_contracts_immutable_dec05(db_session, sample_catalog):
    pricing_svc = PricingService(db_session)
    res_svc = ReservationService(db_session)
    rental_svc = RentalService(db_session)
    now = sample_catalog["now"]
    cat_ski = sample_catalog["cat_ski"]
    cust_1 = sample_catalog["cust_1"]
    cust_2 = sample_catalog["cust_2"]

    # Stará rezervace uzavřena před zdražením (sazba 350 Kč/den)
    res_old = res_svc.create(
        ReservationCreateInput(
            customer_id=cust_1.id,
            reserved_from=now + timedelta(days=2),
            reserved_to=now + timedelta(days=4),
            items=[ReservationLineInput(category_id=cat_ski.id, requested_size="170 cm", quantity=1)],
        ),
        now=now,
    )

    # Zdražení ceníku v průběhu sezóny na 500 Kč/den
    pricing_svc.create_tier(
        PricingTierCreateInput(
            category_id=cat_ski.id,
            min_days=1,
            max_days=None,
            daily_rate=Decimal("500.00"),
            late_penalty_per_day=Decimal("300.00"),
            valid_from=now + timedelta(minutes=5),
        )
    )

    # Převod staré rezervace na výpůjčku musí zachovat původní sazbu 350 Kč/den
    rental_old = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_1.id,
            rented_from=now + timedelta(days=2),
            expected_return_at=now + timedelta(days=4),
            equipment_item_ids=[sample_catalog["ski_1"].id],
            reservation_id=res_old.id,
        ),
        now=now + timedelta(minutes=10),
    )
    assert rental_old.items[0].daily_rate_snapshot == Decimal("350.00")

    # Nová přímá výpůjčka po zdražení už dostane novou sazbu 500 Kč/den
    rental_new = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_2.id,
            rented_from=now + timedelta(days=2),
            expected_return_at=now + timedelta(days=4),
            equipment_item_ids=[sample_catalog["ski_2"].id],
        ),
        now=now + timedelta(minutes=10),
    )
    assert rental_new.items[0].daily_rate_snapshot == Decimal("500.00")


def test_history_protection_prevents_deleting_used_item_or_customer_and_reports(db_session, sample_catalog):
    rental_svc = RentalService(db_session)
    eq_svc = EquipmentService(db_session)
    cust_svc = CustomerService(db_session)
    rep_svc = ReportService(db_session)
    now = sample_catalog["now"]
    ski_1 = sample_catalog["ski_1"]
    cust_1 = sample_catalog["cust_1"]

    r = rental_svc.create(
        RentalCreateInput(
            customer_id=cust_1.id,
            rented_from=now - timedelta(days=3),
            expected_return_at=now - timedelta(days=1),
            equipment_item_ids=[ski_1.id],
        ),
        now=now - timedelta(days=3),
    )
    # Zprávy: co je venku & co je po termínu
    overdue = rep_svc.get_overdue(now=now)
    assert len(overdue) == 1
    assert overdue[0]["inventory_number"] == "SKI-001"
    assert overdue[0]["overdue_days"] == 1
    assert overdue[0]["accrued_penalty"] == Decimal("200.00")

    # Vrátit a ověřit zákaz fyzického smazání kusu i zákazníka s historií
    rental_svc.return_items(
        r.id,
        RentalReturnInput(
            returned_at=now,
            items=[ReturnItemInput(rental_item_id=r.items[0].id)],
        ),
    )
    with pytest.raises(ValidationError):
        eq_svc.delete(ski_1.id)
    with pytest.raises(ValidationError):
        cust_svc.delete(cust_1.id)

    util = rep_svc.get_equipment_utilization()
    ski_stat = next(u for u in util if u["inventory_number"] == "SKI-001")
    assert ski_stat["rental_count"] == 1

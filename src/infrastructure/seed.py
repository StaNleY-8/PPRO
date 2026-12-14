from datetime import timedelta
from decimal import Decimal
from sqlalchemy import inspect
from src.infrastructure.database import SessionLocal, engine
from src.domain.models import (
    Customer,
    DamageRecord,
    EquipmentCategory,
    EquipmentItem,
    PricingTier,
    Rental,
    RentalItem,
    Reservation,
    ReservationItem,
    ServiceRecord,
    User,
)
from src.domain.time_utils import utc_now
from src.application.security import get_password_hash, verify_password


def seed_data() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("users"):
        return

    db = SessionLocal()
    try:
        now = utc_now()

        # 1. Výchozí syntetičtí uživatelé (obsluha)
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            db.add(
                User(
                    username="admin",
                    email="admin@horyavoda.cz",
                    hashed_password=get_password_hash("qwertz78*"),
                    full_name="Martin Řehák (Správce)",
                    role="admin",
                    is_active=True,
                )
            )
        elif not verify_password("qwertz78*", existing_admin.hashed_password):
            existing_admin.hashed_password = get_password_hash("qwertz78*")
        if not db.query(User).filter(User.username == "obsluha").first():
            db.add(
                User(
                    username="obsluha",
                    email="obsluha@horyavoda.cz",
                    hashed_password=get_password_hash("staff123"),
                    full_name="Petra Nová (Přepážka)",
                    role="staff",
                    is_active=True,
                )
            )
        db.flush()

        # 2. Základní kategorie vybavení (všech 6 ze zadání D)
        categories_data = [
            ("SKI", "Sjezdové lyže", "Sjezdové lyže carvingové i all-mountain", Decimal("350.00"), Decimal("200.00")),
            ("SNOWBOARD", "Snowboardy", "Freestyle a all-mountain snowboardy", Decimal("380.00"), Decimal("220.00")),
            ("BOOTS", "Boty", "Lyžařské a snowboardové boty", Decimal("180.00"), Decimal("100.00")),
            ("POLES", "Hole", "Sjezdové a skialpové hole", Decimal("70.00"), Decimal("40.00")),
            ("BOAT", "Lodě", "Kánoe a rafty pro letní sezónu", Decimal("550.00"), Decimal("300.00")),
            ("LIFEJACKET", "Vesty", "Certifikované záchranné a plovací vesty", Decimal("90.00"), Decimal("50.00")),
        ]

        created_categories = {}
        for code, name, desc, rate, penalty in categories_data:
            cat = db.query(EquipmentCategory).filter(EquipmentCategory.code == code).first()
            if not cat:
                cat = EquipmentCategory(code=code, name=name, description=desc)
                db.add(cat)
                db.flush()
            created_categories[code] = cat

            # Ceník pro kategorii (1-3 dny + zvýhodněný 4+ dní)
            has_tier = db.query(PricingTier).filter(PricingTier.category_id == cat.id).first()
            if not has_tier:
                db.add(
                    PricingTier(
                        category_id=cat.id,
                        min_days=1,
                        max_days=3,
                        daily_rate=rate,
                        late_penalty_per_day=penalty,
                        valid_from=now - timedelta(days=90),
                    )
                )
                db.add(
                    PricingTier(
                        category_id=cat.id,
                        min_days=4,
                        max_days=None,
                        daily_rate=(rate * Decimal("0.85")).quantize(Decimal("0.01")),
                        late_penalty_per_day=penalty,
                        valid_from=now - timedelta(days=90),
                    )
                )

        # 3. Syntetické kusy inventáře (dva identické páry lyží 170 cm = 2 záznamy)
        items_data = [
            ("SKI", "SKI-101", "170 cm", 2024, "GOOD", "AVAILABLE", "Po velkém servisu hran"),
            ("SKI", "SKI-102", "165 cm", 2023, "WORN", "IN_SERVICE", "Servis skluznice po kameni"),
            ("SKI", "SKI-103", "170 cm", 2024, "NEW", "RENTED", "Identický pár jako SKI-101"),
            ("SNOWBOARD", "SNB-201", "158 cm", 2024, "NEW", "AVAILABLE", "Nová deska, voskováno"),
            ("BOOTS", "BOT-301", "EU 43", 2023, "GOOD", "RENTED", "Vydezinfikováno, sušeno"),
            ("BOOTS", "BOT-302", "EU 39", 2024, "NEW", "AVAILABLE", "Dámský model"),
            ("POLES", "HOL-601", "125 cm", 2024, "GOOD", "AVAILABLE", "Hliníkové hole"),
            ("POLES", "HOL-602", "120 cm", 2023, "GOOD", "AVAILABLE", "Karbonové hole"),
            ("BOAT", "LOD-401", "Kánoe 2-místná", 2022, "GOOD", "AVAILABLE", "Plastová Vydra s pádly"),
            ("LIFEJACKET", "VES-501", "Velikost L", 2024, "NEW", "AVAILABLE", "Nosnost do 90 kg"),
        ]

        created_items = {}
        for cat_code, inv_num, size, year, wear, state, notes in items_data:
            existing_item = db.query(EquipmentItem).filter(EquipmentItem.inventory_number == inv_num).first()
            if not existing_item and cat_code in created_categories:
                existing_item = EquipmentItem(
                    category_id=created_categories[cat_code].id,
                    inventory_number=inv_num,
                    size_value=size,
                    manufacture_year=year,
                    wear_status=wear,
                    current_state=state,
                    notes=notes,
                )
                db.add(existing_item)
                db.flush()
            created_items[inv_num] = existing_item

        # 4. Syntetičtí zákazníci
        customers_data = [
            ("Jan", "Novotný", "+420 777 111 222", "OP-900111", "Pravidelný lyžař"),
            ("Petra", "Svobodová", "+420 602 333 444", "OP-900222", "Preferuje dámské boty EU 39"),
            ("Tomáš", "Dvořák", "+420 731 555 666", "PAS-800333", "Letní vodák"),
        ]
        created_customers = {}
        for first, last, phone, id_card, notes in customers_data:
            cust = db.query(Customer).filter(Customer.id_card_number == id_card).first()
            if not cust:
                cust = Customer(
                    first_name=first,
                    last_name=last,
                    phone=phone,
                    id_card_number=id_card,
                    notes=notes,
                    is_active=True,
                )
                db.add(cust)
                db.flush()
            created_customers[id_card] = cust

        # 5. Aktivní servisní záznam pro SKI-102
        ski_102 = created_items.get("SKI-102")
        if ski_102 and not db.query(ServiceRecord).filter(ServiceRecord.equipment_item_id == ski_102.id).first():
            db.add(
                ServiceRecord(
                    equipment_item_id=ski_102.id,
                    service_type="BASE_REPAIR",
                    status="IN_PROGRESS",
                    started_at=now - timedelta(hours=36),
                    planned_finish_at=now + timedelta(days=2),
                    description="Zalévání hluboké rýhy na skluznici a přebroušení hran",
                    cost=Decimal("450.00"),
                )
            )

        # 6. Ukázková aktivní a po termínu výpůjčka (VYP-2026-0001)
        if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0001").first():
            cust1 = created_customers["OP-900111"]
            ski_103 = created_items["SKI-103"]
            bot_301 = created_items["BOT-301"]
            rental = Rental(
                rental_number="VYP-2026-0001",
                customer_id=cust1.id,
                status="OPEN",
                rented_from=now - timedelta(days=4),
                expected_return_at=now - timedelta(days=1),
                deposit_amount=Decimal("2000.00"),
                deposit_status="HELD",
                deposit_refunded_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
                billable_days=3,
                base_price=Decimal("1590.00"),
                total_penalty=Decimal("0.00"),
                total_damage_fee=Decimal("0.00"),
                final_total_price=Decimal("1590.00"),
                notes="Vzorová aktivní výpůjčka po termínu pro demonstraci přehledů",
            )
            rental.items.append(
                RentalItem(
                    equipment_item_id=ski_103.id,
                    picked_up_at=now - timedelta(days=4),
                    expected_returned_at=now - timedelta(days=1),
                    daily_rate_snapshot=Decimal("350.00"),
                    late_penalty_rate_snapshot=Decimal("200.00"),
                    billable_days_snapshot=3,
                    item_price_snapshot=Decimal("1050.00"),
                    status="ISSUED",
                )
            )
            rental.items.append(
                RentalItem(
                    equipment_item_id=bot_301.id,
                    picked_up_at=now - timedelta(days=4),
                    expected_returned_at=now - timedelta(days=1),
                    daily_rate_snapshot=Decimal("180.00"),
                    late_penalty_rate_snapshot=Decimal("100.00"),
                    billable_days_snapshot=3,
                    item_price_snapshot=Decimal("540.00"),
                    status="ISSUED",
                )
            )
            db.add(rental)

        # 7. Ukázkové rezervace (budoucí typová + expirovaná k uvolnění)
        if not db.query(Reservation).filter(Reservation.reservation_number == "RES-2026-0001").first():
            cust2 = created_customers["OP-900222"]
            res_future = Reservation(
                reservation_number="RES-2026-0001",
                customer_id=cust2.id,
                reserved_from=now + timedelta(days=3),
                reserved_to=now + timedelta(days=5),
                hold_until=(now + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0),
                status="ACTIVE",
                notes="Telefonická rezervace na víkend (lyže 170 cm + boty EU 39)",
            )
            res_future.items.append(
                ReservationItem(
                    category_id=created_categories["SKI"].id,
                    requested_size="170 cm",
                    size_tolerance=2.0,
                    quantity=1,
                    daily_rate_snapshot=Decimal("350.00"),
                    late_penalty_rate_snapshot=Decimal("200.00"),
                )
            )
            res_future.items.append(
                ReservationItem(
                    category_id=created_categories["BOOTS"].id,
                    requested_size="EU 39",
                    size_tolerance=0.0,
                    quantity=1,
                    daily_rate_snapshot=Decimal("180.00"),
                    late_penalty_rate_snapshot=Decimal("100.00"),
                )
            )
            db.add(res_future)

        if not db.query(Reservation).filter(Reservation.reservation_number == "RES-2026-0002").first():
            cust3 = created_customers["PAS-800333"]
            res_exp = Reservation(
                reservation_number="RES-2026-0002",
                customer_id=cust3.id,
                reserved_from=now - timedelta(hours=3),
                reserved_to=now + timedelta(days=1),
                hold_until=now - timedelta(hours=1),
                status="EXPIRED_PENDING_RELEASE",
                notes="Nevyzvednuto do 10:00 – připraveno k uvolnění pro frontu",
            )
            res_exp.items.append(
                ReservationItem(
                    category_id=created_categories["SNOWBOARD"].id,
                    requested_size="158 cm",
                    size_tolerance=2.0,
                    quantity=1,
                    daily_rate_snapshot=Decimal("380.00"),
                    late_penalty_rate_snapshot=Decimal("220.00"),
                )
            )
            db.add(res_exp)

        db.flush()
        rates = {code: (rate, penalty) for code, _n, _d, rate, penalty in categories_data}
        _seed_extended(db, now, created_categories, created_items, created_customers, rates)

        db.commit()
    finally:
        db.close()


def _seed_extended(db, now, categories, items, customers, rates) -> None:
    """Doplní další syntetická data, aby byly všechny záložky a přehledy bohatě naplněné."""
    extra_items = [
        ("SKI", "SKI-104", "160 cm", 2024, "NEW", "AVAILABLE", "Dámské carvingové lyže"),
        ("SKI", "SKI-105", "175 cm", 2024, "GOOD", "RENTED", "All-mountain lyže pro pokročilé"),
        ("SKI", "SKI-106", "170 cm", 2023, "GOOD", "AVAILABLE", "Často půjčovaný univerzální model"),
        ("SKI", "SKI-107", "180 cm", 2022, "WORN", "AVAILABLE", "Delší sjezdové lyže"),
        ("SKI", "SKI-108", "155 cm", 2019, "WORN", "RETIRED", "Vyřazeno po 6 sezónách – zachována historie"),
        ("SNOWBOARD", "SNB-202", "152 cm", 2024, "GOOD", "AVAILABLE", "Dámský all-mountain snowboard"),
        ("SNOWBOARD", "SNB-203", "162 cm", 2023, "WORN", "IN_SERVICE", "Čeká na přebroušení hran a vosk"),
        ("BOOTS", "BOT-303", "EU 40", 2024, "NEW", "AVAILABLE", "Pohodlné rekreační boty"),
        ("BOOTS", "BOT-304", "EU 44", 2023, "GOOD", "RENTED", "Pánské lyžařské boty"),
        ("BOOTS", "BOT-305", "EU 42", 2023, "GOOD", "RENTED", "Zůstaly u zákazníka při částečném vrácení"),
        ("POLES", "HOL-603", "130 cm", 2024, "NEW", "RENTED", "Pánské sjezdové hole"),
        ("POLES", "HOL-604", "115 cm", 2024, "GOOD", "AVAILABLE", "Juniorské / dámské hole"),
        ("BOAT", "LOD-402", "Raft 6-místný", 2023, "GOOD", "AVAILABLE", "Colorado 450 pro větší skupinu"),
        ("BOAT", "LOD-403", "Kajak 1-místný", 2024, "NEW", "AVAILABLE", "Turistický kajak s pádlem"),
        ("LIFEJACKET", "VES-502", "Velikost M", 2024, "GOOD", "AVAILABLE", "Nosnost do 70 kg"),
        ("LIFEJACKET", "VES-503", "Velikost XL", 2023, "GOOD", "AVAILABLE", "Nosnost nad 90 kg"),
    ]
    for cat_code, inv_num, size, year, wear, state, notes in extra_items:
        existing = db.query(EquipmentItem).filter(EquipmentItem.inventory_number == inv_num).first()
        if not existing and cat_code in categories:
            existing = EquipmentItem(
                category_id=categories[cat_code].id,
                inventory_number=inv_num,
                size_value=size,
                manufacture_year=year,
                wear_status=wear,
                current_state=state,
                notes=notes,
            )
            db.add(existing)
            db.flush()
        if existing:
            items[inv_num] = existing

    extra_customers = [
        ("Lukáš", "Procházka", "+420 604 123 456", "OP-900444", "Půjčuje komplet lyže + boty"),
        ("Tereza", "Kučerová", "+420 721 234 567", "OP-900555", "Víkendové výpůjčky"),
        ("Martin", "Veselý", "+420 775 345 678", "OP-900666", "Snowboardista"),
        ("Klára", "Horáková", "+420 608 456 789", "OP-900777", "Rodinné výlety na vodu"),
        ("Ondřej", "Marek", "+420 732 567 890", "PAS-800888", "Zahraniční pas"),
        ("Barbora", "Králová", "+420 724 678 901", "OP-900999", "Stálá zákaznice"),
        ("Jakub", "Beneš", "+420 603 789 012", "OP-901010", "Letní i zimní sezóna"),
    ]
    for first, last, phone, id_card, notes in extra_customers:
        cust = db.query(Customer).filter(Customer.id_card_number == id_card).first()
        if not cust:
            cust = Customer(
                first_name=first,
                last_name=last,
                phone=phone,
                id_card_number=id_card,
                notes=notes,
                is_active=True,
            )
            db.add(cust)
            db.flush()
        customers[id_card] = cust

    # Další servisní záznamy (probíhající, plánovaný i historické dokončené)
    snb_203 = items.get("SNB-203")
    if snb_203 and not db.query(ServiceRecord).filter(ServiceRecord.equipment_item_id == snb_203.id).first():
        db.add(
            ServiceRecord(
                equipment_item_id=snb_203.id,
                service_type="EDGE_SHARPENING",
                status="IN_PROGRESS",
                started_at=now - timedelta(hours=14),
                planned_finish_at=now + timedelta(days=1),
                description="Broušení hran a voskování za tepla",
                cost=Decimal("320.00"),
            )
        )

    lod_402 = items.get("LOD-402")
    if lod_402 and not db.query(ServiceRecord).filter(ServiceRecord.equipment_item_id == lod_402.id).first():
        db.add(
            ServiceRecord(
                equipment_item_id=lod_402.id,
                service_type="GENERAL_MAINTENANCE",
                status="PLANNED",
                started_at=now + timedelta(days=10),
                planned_finish_at=now + timedelta(days=12),
                description="Předsezónní tlaková zkouška ventilů raftu",
                cost=Decimal("250.00"),
            )
        )

    ski_101 = items.get("SKI-101")
    if ski_101 and not db.query(ServiceRecord).filter(ServiceRecord.equipment_item_id == ski_101.id).first():
        db.add(
            ServiceRecord(
                equipment_item_id=ski_101.id,
                service_type="WAXING",
                status="COMPLETED",
                started_at=now - timedelta(days=18),
                planned_finish_at=now - timedelta(days=17),
                finished_at=now - timedelta(days=17),
                description="Pravidelný servis hran a voskování",
                cost=Decimal("290.00"),
            )
        )

    # VYP-2026-0002: aktivní výpůjčka v termínu (3 kusy)
    if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0002").first():
        r2 = Rental(
            rental_number="VYP-2026-0002",
            customer_id=customers["OP-900444"].id,
            status="OPEN",
            rented_from=now - timedelta(hours=5),
            expected_return_at=now + timedelta(days=2),
            deposit_amount=Decimal("2000.00"),
            deposit_status="HELD",
            deposit_refunded_amount=Decimal("0.00"),
            discount_amount=Decimal("100.00"),
            billable_days=2,
            base_price=Decimal("1200.00"),
            total_penalty=Decimal("0.00"),
            total_damage_fee=Decimal("0.00"),
            final_total_price=Decimal("1100.00"),
            notes="Kompletní zimní set s věrnostní slevou 100 Kč",
        )
        for inv, cat_code in [("SKI-105", "SKI"), ("BOT-304", "BOOTS"), ("HOL-603", "POLES")]:
            rate, pen = rates[cat_code]
            r2.items.append(
                RentalItem(
                    equipment_item_id=items[inv].id,
                    picked_up_at=now - timedelta(hours=5),
                    expected_returned_at=now + timedelta(days=2),
                    daily_rate_snapshot=rate,
                    late_penalty_rate_snapshot=pen,
                    billable_days_snapshot=2,
                    item_price_snapshot=rate * 2,
                    status="ISSUED",
                )
            )
        db.add(r2)

    # VYP-2026-0003: částečně vrácená výpůjčka (lyže vráceny včas, boty stále venku)
    if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0003").first():
        r3 = Rental(
            rental_number="VYP-2026-0003",
            customer_id=customers["OP-900555"].id,
            status="PARTIALLY_RETURNED",
            rented_from=now - timedelta(days=2),
            expected_return_at=now + timedelta(hours=6),
            deposit_amount=Decimal("1500.00"),
            deposit_status="HELD",
            deposit_refunded_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            billable_days=2,
            base_price=Decimal("1060.00"),
            total_penalty=Decimal("0.00"),
            total_damage_fee=Decimal("0.00"),
            final_total_price=Decimal("1060.00"),
            notes="Lyže vráceny odpoledne, boty si zákaznice ponechala do večera",
        )
        r3.items.append(
            RentalItem(
                equipment_item_id=items["SKI-106"].id,
                picked_up_at=now - timedelta(days=2),
                expected_returned_at=now + timedelta(hours=6),
                actual_returned_at=now - timedelta(hours=2),
                daily_rate_snapshot=rates["SKI"][0],
                late_penalty_rate_snapshot=rates["SKI"][1],
                billable_days_snapshot=2,
                item_price_snapshot=rates["SKI"][0] * 2,
                status="RETURNED",
            )
        )
        r3.items.append(
            RentalItem(
                equipment_item_id=items["BOT-305"].id,
                picked_up_at=now - timedelta(days=2),
                expected_returned_at=now + timedelta(hours=6),
                daily_rate_snapshot=rates["BOOTS"][0],
                late_penalty_rate_snapshot=rates["BOOTS"][1],
                billable_days_snapshot=2,
                item_price_snapshot=rates["BOOTS"][0] * 2,
                status="ISSUED",
            )
        )
        db.add(r3)

    # VYP-2026-0004: historická uzavřená výpůjčka (lyže + hole)
    if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0004").first():
        r4 = Rental(
            rental_number="VYP-2026-0004",
            customer_id=customers["OP-900999"].id,
            status="RETURNED",
            rented_from=now - timedelta(days=14),
            expected_return_at=now - timedelta(days=11),
            deposit_amount=Decimal("1500.00"),
            deposit_status="REFUNDED",
            deposit_refunded_amount=Decimal("1500.00"),
            discount_amount=Decimal("50.00"),
            billable_days=3,
            base_price=Decimal("1260.00"),
            total_penalty=Decimal("0.00"),
            total_damage_fee=Decimal("0.00"),
            final_total_price=Decimal("1210.00"),
            notes="Vráceno v pořádku",
            closed_at=now - timedelta(days=11),
        )
        for inv, cat_code in [("SKI-101", "SKI"), ("HOL-601", "POLES")]:
            rate, pen = rates[cat_code]
            r4.items.append(
                RentalItem(
                    equipment_item_id=items[inv].id,
                    picked_up_at=now - timedelta(days=14),
                    expected_returned_at=now - timedelta(days=11),
                    actual_returned_at=now - timedelta(days=11),
                    daily_rate_snapshot=rate,
                    late_penalty_rate_snapshot=pen,
                    billable_days_snapshot=3,
                    item_price_snapshot=rate * 3,
                    status="RETURNED",
                )
            )
        db.add(r4)

    # VYP-2026-0005: historická výpůjčka se zpožděním a drobným poškozením (odečet z kauce)
    if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0005").first():
        r5 = Rental(
            rental_number="VYP-2026-0005",
            customer_id=customers["OP-900666"].id,
            status="RETURNED",
            rented_from=now - timedelta(days=10),
            expected_return_at=now - timedelta(days=8),
            deposit_amount=Decimal("1500.00"),
            deposit_status="PARTIALLY_REFUNDED",
            deposit_refunded_amount=Decimal("1150.00"),
            discount_amount=Decimal("0.00"),
            billable_days=2,
            base_price=Decimal("760.00"),
            total_penalty=Decimal("220.00"),
            total_damage_fee=Decimal("350.00"),
            final_total_price=Decimal("1330.00"),
            notes="Vráceno o 1 den později s rýhou na skluznici",
            closed_at=now - timedelta(days=7),
        )
        ri_snb = RentalItem(
            equipment_item_id=items["SNB-201"].id,
            picked_up_at=now - timedelta(days=10),
            expected_returned_at=now - timedelta(days=8),
            actual_returned_at=now - timedelta(days=7),
            daily_rate_snapshot=rates["SNOWBOARD"][0],
            late_penalty_rate_snapshot=rates["SNOWBOARD"][1],
            billable_days_snapshot=2,
            item_price_snapshot=rates["SNOWBOARD"][0] * 2,
            penalty_amount=Decimal("220.00"),
            status="DAMAGED",
        )
        r5.items.append(ri_snb)
        db.add(r5)
        db.flush()

        srv_hist = ServiceRecord(
            equipment_item_id=items["SNB-201"].id,
            service_type="BASE_REPAIR",
            status="COMPLETED",
            started_at=now - timedelta(days=7),
            finished_at=now - timedelta(days=6),
            description="Oprava rýhy po výpůjčce VYP-2026-0005",
            cost=Decimal("350.00"),
        )
        db.add(srv_hist)
        db.flush()
        db.add(
            DamageRecord(
                rental_item_id=ri_snb.id,
                equipment_item_id=items["SNB-201"].id,
                description="Škrábanec na skluznici u patky",
                severity="MINOR",
                damage_fee=Decimal("350.00"),
                deducted_from_deposit=Decimal("350.00"),
                auto_service_record_id=srv_hist.id,
            )
        )

    # VYP-2026-0006: historická letní výpůjčka (kánoe + 2 vesty)
    if not db.query(Rental).filter(Rental.rental_number == "VYP-2026-0006").first():
        r6 = Rental(
            rental_number="VYP-2026-0006",
            customer_id=customers["OP-900777"].id,
            status="RETURNED",
            rented_from=now - timedelta(days=25),
            expected_return_at=now - timedelta(days=23),
            deposit_amount=Decimal("1000.00"),
            deposit_status="REFUNDED",
            deposit_refunded_amount=Decimal("1000.00"),
            discount_amount=Decimal("0.00"),
            billable_days=2,
            base_price=Decimal("1460.00"),
            total_penalty=Decimal("0.00"),
            total_damage_fee=Decimal("0.00"),
            final_total_price=Decimal("1460.00"),
            notes="Víkendový sjezd řeky",
            closed_at=now - timedelta(days=23),
        )
        for inv, cat_code in [("LOD-401", "BOAT"), ("VES-501", "LIFEJACKET"), ("VES-502", "LIFEJACKET")]:
            rate, pen = rates[cat_code]
            r6.items.append(
                RentalItem(
                    equipment_item_id=items[inv].id,
                    picked_up_at=now - timedelta(days=25),
                    expected_returned_at=now - timedelta(days=23),
                    actual_returned_at=now - timedelta(days=23),
                    daily_rate_snapshot=rate,
                    late_penalty_rate_snapshot=pen,
                    billable_days_snapshot=2,
                    item_price_snapshot=rate * 2,
                    status="RETURNED",
                )
            )
        db.add(r6)

    # Další rezervace
    if not db.query(Reservation).filter(Reservation.reservation_number == "RES-2026-0003").first():
        res3 = Reservation(
            reservation_number="RES-2026-0003",
            customer_id=customers["OP-901010"].id,
            reserved_from=now + timedelta(days=4),
            reserved_to=now + timedelta(days=6),
            hold_until=(now + timedelta(days=4)).replace(hour=10, minute=0, second=0, microsecond=0),
            status="ACTIVE",
            notes="Pár na víkend: 2x lyže + 2x hole",
        )
        res3.items.append(
            ReservationItem(
                category_id=categories["SKI"].id,
                requested_size="165 cm",
                size_tolerance=5.0,
                quantity=2,
                daily_rate_snapshot=rates["SKI"][0],
                late_penalty_rate_snapshot=rates["SKI"][1],
            )
        )
        res3.items.append(
            ReservationItem(
                category_id=categories["POLES"].id,
                requested_size="120 cm",
                size_tolerance=5.0,
                quantity=2,
                daily_rate_snapshot=rates["POLES"][0],
                late_penalty_rate_snapshot=rates["POLES"][1],
            )
        )
        db.add(res3)

    if not db.query(Reservation).filter(Reservation.reservation_number == "RES-2026-0004").first():
        res4 = Reservation(
            reservation_number="RES-2026-0004",
            customer_id=customers["PAS-800888"].id,
            reserved_from=now + timedelta(days=6),
            reserved_to=now + timedelta(days=8),
            hold_until=(now + timedelta(days=6)).replace(hour=10, minute=0, second=0, microsecond=0),
            status="ACTIVE",
            notes="Snowboard 152 cm + boty EU 40",
        )
        res4.items.append(
            ReservationItem(
                category_id=categories["SNOWBOARD"].id,
                requested_size="152 cm",
                size_tolerance=2.0,
                quantity=1,
                daily_rate_snapshot=rates["SNOWBOARD"][0],
                late_penalty_rate_snapshot=rates["SNOWBOARD"][1],
            )
        )
        res4.items.append(
            ReservationItem(
                category_id=categories["BOOTS"].id,
                requested_size="EU 40",
                size_tolerance=0.0,
                quantity=1,
                daily_rate_snapshot=rates["BOOTS"][0],
                late_penalty_rate_snapshot=rates["BOOTS"][1],
            )
        )
        db.add(res4)

    if not db.query(Reservation).filter(Reservation.reservation_number == "RES-2026-0005").first():
        res5 = Reservation(
            reservation_number="RES-2026-0005",
            customer_id=customers["OP-900999"].id,
            reserved_from=now - timedelta(days=5),
            reserved_to=now - timedelta(days=3),
            hold_until=now - timedelta(days=5),
            status="RELEASED",
            notes="Uvolněná starší nevyzvednutá rezervace",
        )
        res5.items.append(
            ReservationItem(
                category_id=categories["SKI"].id,
                requested_size="160 cm",
                size_tolerance=2.0,
                quantity=1,
                daily_rate_snapshot=rates["SKI"][0],
                late_penalty_rate_snapshot=rates["SKI"][1],
            )
        )
        db.add(res5)


if __name__ == "__main__":
    seed_data()

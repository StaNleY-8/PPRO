from datetime import datetime, timedelta
from decimal import Decimal
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.domain.models import Base, Customer, EquipmentCategory, EquipmentItem, PricingTier
from src.domain.time_utils import utc_now


@pytest.fixture()
def db_session():
    """Izolovaná in-memory SQLite databáze pro čisté unit/integrační testy byznys logiky."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def sample_catalog(db_session):
    """Vytvoří testovací kategorie, ceník, 3 kusy vybavení a 2 zákazníky."""
    now = utc_now()
    cat_ski = EquipmentCategory(code="SKI", name="Sjezdové lyže", description="Lyže")
    cat_boots = EquipmentCategory(code="BOOTS", name="Boty", description="Boty")
    db_session.add_all([cat_ski, cat_boots])
    db_session.flush()

    tier_ski = PricingTier(
        category_id=cat_ski.id,
        min_days=1,
        max_days=None,
        daily_rate=Decimal("350.00"),
        late_penalty_per_day=Decimal("200.00"),
        valid_from=now - timedelta(days=30),
    )
    tier_boots = PricingTier(
        category_id=cat_boots.id,
        min_days=1,
        max_days=None,
        daily_rate=Decimal("180.00"),
        late_penalty_per_day=Decimal("100.00"),
        valid_from=now - timedelta(days=30),
    )
    db_session.add_all([tier_ski, tier_boots])

    ski_1 = EquipmentItem(
        category_id=cat_ski.id,
        inventory_number="SKI-001",
        size_value="170 cm",
        manufacture_year=2024,
        wear_status="NEW",
        current_state="AVAILABLE",
    )
    ski_2 = EquipmentItem(
        category_id=cat_ski.id,
        inventory_number="SKI-002",
        size_value="170 cm",
        manufacture_year=2023,
        wear_status="GOOD",
        current_state="AVAILABLE",
    )
    boots_1 = EquipmentItem(
        category_id=cat_boots.id,
        inventory_number="BOT-001",
        size_value="EU 42",
        manufacture_year=2024,
        wear_status="GOOD",
        current_state="AVAILABLE",
    )
    db_session.add_all([ski_1, ski_2, boots_1])

    cust_1 = Customer(
        first_name="Karel",
        last_name="Test",
        phone="+420 700 100 200",
        id_card_number="OP-111111",
    )
    cust_2 = Customer(
        first_name="Eva",
        last_name="Testová",
        phone="+420 700 300 400",
        id_card_number="OP-222222",
    )
    db_session.add_all([cust_1, cust_2])
    db_session.commit()

    return {
        "cat_ski": cat_ski,
        "cat_boots": cat_boots,
        "ski_1": ski_1,
        "ski_2": ski_2,
        "boots_1": boots_1,
        "cust_1": cust_1,
        "cust_2": cust_2,
        "now": now,
    }

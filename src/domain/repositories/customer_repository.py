from typing import List, Optional
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload
from src.domain.models.customer import Customer


class CustomerRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, customer_id: str) -> Optional[Customer]:
        stmt = (
            select(Customer)
            .options(joinedload(Customer.rentals), joinedload(Customer.reservations))
            .where(Customer.id == customer_id)
        )
        return self.db.scalars(stmt).unique().first()

    def get_by_id_card(self, id_card_number: str) -> Optional[Customer]:
        stmt = select(Customer).where(Customer.id_card_number == id_card_number)
        return self.db.scalars(stmt).first()

    def get_all(self, search: Optional[str] = None, active_only: bool = False) -> List[Customer]:
        stmt = select(Customer).order_by(Customer.last_name, Customer.first_name)
        if active_only:
            stmt = stmt.where(Customer.is_active.is_(True))
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Customer.first_name.ilike(pattern),
                    Customer.last_name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                    Customer.id_card_number.ilike(pattern),
                )
            )
        return list(self.db.scalars(stmt).all())

    def create(self, customer: Customer) -> Customer:
        self.db.add(customer)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def update(self, customer: Customer) -> Customer:
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def delete(self, customer: Customer) -> None:
        self.db.delete(customer)
        self.db.commit()

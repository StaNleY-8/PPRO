from typing import List, Optional
from sqlalchemy.orm import Session
from src.domain.exceptions import NotFoundError, ValidationError
from src.domain.models.customer import Customer
from src.domain.repositories.customer_repository import CustomerRepository
from src.application.dtos import CustomerCreateInput, CustomerUpdateInput


class CustomerService:
    def __init__(self, db: Session):
        self.customer_repo = CustomerRepository(db)

    def get_all(self, search: Optional[str] = None, active_only: bool = False) -> List[Customer]:
        return self.customer_repo.get_all(search=search, active_only=active_only)

    def get_by_id(self, customer_id: str) -> Customer:
        customer = self.customer_repo.get_by_id(customer_id)
        if not customer:
            raise NotFoundError(f"Zákazník s ID '{customer_id}' nebyl nalezen.")
        return customer

    def create(self, data: CustomerCreateInput) -> Customer:
        id_card_clean = data.id_card_number.strip().upper()
        existing = self.customer_repo.get_by_id_card(id_card_clean)
        if existing:
            raise ValidationError(f"Zákazník s číslem dokladu '{id_card_clean}' již existuje.")

        customer = Customer(
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            phone=data.phone.strip(),
            id_card_number=id_card_clean,
            notes=data.notes.strip(),
            is_active=True,
        )
        return self.customer_repo.create(customer)

    def update(self, customer_id: str, data: CustomerUpdateInput) -> Customer:
        customer = self.get_by_id(customer_id)

        if data.id_card_number is not None:
            new_card = data.id_card_number.strip().upper()
            if new_card != customer.id_card_number:
                existing = self.customer_repo.get_by_id_card(new_card)
                if existing:
                    raise ValidationError(f"Číslo dokladu '{new_card}' již patří jinému zákazníkovi.")
                customer.id_card_number = new_card

        if data.first_name is not None:
            customer.first_name = data.first_name.strip()
        if data.last_name is not None:
            customer.last_name = data.last_name.strip()
        if data.phone is not None:
            customer.phone = data.phone.strip()
        if data.notes is not None:
            customer.notes = data.notes.strip()
        if data.is_active is not None:
            customer.is_active = data.is_active

        return self.customer_repo.update(customer)

    def delete(self, customer_id: str) -> None:
        customer = self.get_by_id(customer_id)
        if customer.rentals or customer.reservations:
            raise ValidationError(
                "Zákazníka s historií výpůjček nebo rezervací nelze smazat. Můžete jej deaktivovat."
            )
        self.customer_repo.delete(customer)

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from src.domain.exceptions import NotFoundError, ValidationError
from src.domain.repositories.equipment_repository import EquipmentRepository
from src.domain.repositories.category_repository import CategoryRepository
from src.domain.models.equipment import EquipmentItem
from src.application.dtos import EquipmentCreateInput, EquipmentUpdateInput

VALID_STATES = {"AVAILABLE", "RESERVED", "RENTED", "IN_SERVICE", "RETIRED"}
VALID_WEAR = {"NEW", "GOOD", "WORN", "DAMAGED"}


class EquipmentService:
    def __init__(self, db: Session):
        self.equipment_repo = EquipmentRepository(db)
        self.category_repo = CategoryRepository(db)

    def get_all(
        self,
        category_id: Optional[str] = None,
        current_state: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[EquipmentItem]:
        return self.equipment_repo.get_all(
            category_id=category_id,
            current_state=current_state,
            skip=skip,
            limit=limit,
        )

    def get_by_id(self, item_id: str) -> EquipmentItem:
        item = self.equipment_repo.get_by_id(item_id)
        if not item:
            raise NotFoundError(f"Kus vybavení s ID '{item_id}' nebyl nalezen.")
        return item

    def get_history(self, item_id: str) -> Dict[str, Any]:
        item = self.get_by_id(item_id)
        rental_items = self.equipment_repo.get_rental_history(item_id)
        service_records = self.equipment_repo.get_service_history(item_id)
        return {
            "item": item,
            "rental_history": rental_items,
            "service_history": service_records,
        }

    def create(self, data: EquipmentCreateInput) -> EquipmentItem:
        category = self.category_repo.get_by_id(data.category_id)
        if not category:
            raise ValidationError(f"Zadaná kategorie s ID '{data.category_id}' neexistuje.")

        inv_clean = data.inventory_number.strip().upper()
        existing = self.equipment_repo.get_by_inventory_number(inv_clean)
        if existing:
            raise ValidationError(f"Kus s inventárním číslem '{inv_clean}' již v evidenci existuje.")

        state = data.current_state.upper()
        if state not in VALID_STATES:
            raise ValidationError(f"Neplatný stav '{data.current_state}'. Povolené: {', '.join(sorted(VALID_STATES))}")
        wear = data.wear_status.upper()
        if wear not in VALID_WEAR:
            raise ValidationError(f"Neplatné opotřebení '{data.wear_status}'. Povolené: {', '.join(sorted(VALID_WEAR))}")

        item = EquipmentItem(
            category_id=data.category_id,
            inventory_number=inv_clean,
            size_value=data.size_value.strip(),
            manufacture_year=data.manufacture_year,
            wear_status=wear,
            current_state=state,
            notes=data.notes.strip(),
        )
        return self.equipment_repo.create(item)

    def update(self, item_id: str, data: EquipmentUpdateInput) -> EquipmentItem:
        item = self.get_by_id(item_id)

        if data.category_id is not None:
            cat = self.category_repo.get_by_id(data.category_id)
            if not cat:
                raise ValidationError(f"Kategorie s ID '{data.category_id}' neexistuje.")
            item.category_id = data.category_id

        if data.inventory_number is not None:
            new_inv = data.inventory_number.strip().upper()
            if new_inv != item.inventory_number:
                existing = self.equipment_repo.get_by_inventory_number(new_inv)
                if existing:
                    raise ValidationError(f"Inventární číslo '{new_inv}' je již obsazeno.")
                item.inventory_number = new_inv

        if data.size_value is not None:
            item.size_value = data.size_value.strip()

        if data.manufacture_year is not None:
            item.manufacture_year = data.manufacture_year

        if data.wear_status is not None:
            wear = data.wear_status.upper()
            if wear not in VALID_WEAR:
                raise ValidationError(f"Neplatné opotřebení '{data.wear_status}'.")
            item.wear_status = wear

        if data.current_state is not None:
            state = data.current_state.upper()
            if state not in VALID_STATES:
                raise ValidationError(f"Neplatný stav '{data.current_state}'.")
            if item.current_state == "RENTED" and state == "AVAILABLE":
                raise ValidationError(
                    "Zapůjčený kus nelze označit za volný bez zaevidování vrácení výpůjčky."
                )
            item.current_state = state

        if data.notes is not None:
            item.notes = data.notes.strip()

        return self.equipment_repo.update(item)

    def delete(self, item_id: str) -> None:
        item = self.get_by_id(item_id)
        if item.current_state == "RENTED":
            raise ValidationError("Nelze smazat kus, který je aktuálně zapůjčen zákazníkovi.")
        if self.equipment_repo.has_history(item_id):
            raise ValidationError(
                "Kus má historii výpůjček, rezervací nebo servisu a nelze jej smazat. Přepněte jej do stavu RETIRED."
            )
        self.equipment_repo.delete(item)

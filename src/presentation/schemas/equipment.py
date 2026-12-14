from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from src.presentation.schemas.category import CategoryResponse


class EquipmentBase(BaseModel):
    category_id: str = Field(..., description="ID kategorie vybavení")
    inventory_number: str = Field(..., min_length=2, max_length=50, json_schema_extra={"example": "SKI-101"})
    size_value: str = Field(..., min_length=1, max_length=50, json_schema_extra={"example": "170 cm"})
    manufacture_year: int = Field(..., ge=1990, le=2030, json_schema_extra={"example": 2024})
    wear_status: str = Field("GOOD", json_schema_extra={"example": "GOOD"})  # NEW, GOOD, WORN, DAMAGED
    current_state: str = Field("AVAILABLE", json_schema_extra={"example": "AVAILABLE"})  # AVAILABLE, RESERVED, RENTED, IN_SERVICE, RETIRED
    notes: str = Field("", json_schema_extra={"example": "Hrany po broušení"})


class EquipmentCreateRequest(EquipmentBase):
    pass


class EquipmentUpdateRequest(BaseModel):
    category_id: Optional[str] = None
    inventory_number: Optional[str] = None
    size_value: Optional[str] = None
    manufacture_year: Optional[int] = None
    wear_status: Optional[str] = None
    current_state: Optional[str] = None
    notes: Optional[str] = None


class EquipmentResponse(EquipmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryResponse] = None

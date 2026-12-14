from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from src.presentation.schemas.equipment import EquipmentResponse


class ServiceCreateRequest(BaseModel):
    equipment_item_id: str
    service_type: str = Field(..., description="EDGE_SHARPENING, WAXING, BASE_REPAIR, BINDING_CHECK, GENERAL_MAINTENANCE")
    status: str = Field("IN_PROGRESS", description="PLANNED nebo IN_PROGRESS")
    started_at: Optional[datetime] = None
    planned_finish_at: Optional[datetime] = None
    description: str = Field("", max_length=1000)
    cost: Decimal = Field(Decimal("0.00"), ge=0)


class ServiceCompleteRequest(BaseModel):
    finished_at: Optional[datetime] = None
    cost: Optional[Decimal] = Field(None, ge=0)
    description: Optional[str] = Field(None, max_length=1000)


class ServiceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    equipment_item_id: str
    service_type: str
    status: str
    started_at: datetime
    planned_finish_at: Optional[datetime]
    finished_at: Optional[datetime]
    description: str
    cost: Decimal
    created_at: datetime
    equipment_item: Optional[EquipmentResponse] = None

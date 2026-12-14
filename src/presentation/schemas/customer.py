from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class CustomerCreateRequest(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=80)
    last_name: str = Field(..., min_length=1, max_length=80)
    phone: str = Field(..., min_length=3, max_length=30)
    id_card_number: str = Field(..., min_length=3, max_length=50)
    notes: str = Field("", max_length=500)


class CustomerUpdateRequest(BaseModel):
    first_name: Optional[str] = Field(None, min_length=1, max_length=80)
    last_name: Optional[str] = Field(None, min_length=1, max_length=80)
    phone: Optional[str] = Field(None, min_length=3, max_length=30)
    id_card_number: Optional[str] = Field(None, min_length=3, max_length=50)
    notes: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    first_name: str
    last_name: str
    phone: str
    id_card_number: str
    notes: str
    is_active: bool
    created_at: datetime

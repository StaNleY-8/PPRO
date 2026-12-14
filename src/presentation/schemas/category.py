from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=30, json_schema_extra={"example": "SKI"})
    name: str = Field(..., min_length=2, max_length=100, json_schema_extra={"example": "Sjezdové lyže"})
    description: str = Field("", max_length=255, json_schema_extra={"example": "Sjezdové lyže pro dospělé i děti"})


class CategoryCreateRequest(CategoryBase):
    pass


class CategoryUpdateRequest(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)
    description: str | None = Field(None, max_length=255)


class CategoryResponse(CategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime

from datetime import datetime

from pydantic import BaseModel


class OfficeItemBase(BaseModel):
    name: str
    unit: str
    model: str | None = "/"
    price: float = 0.0
    accounting_price: float = 0.0
    safety_stock: float = 0.0
    enabled: bool = True
    note: str | None = None


class OfficeItemCreate(OfficeItemBase):
    pass


class OfficeItemUpdate(BaseModel):
    name: str | None = None
    unit: str | None = None
    model: str | None = None
    price: float | None = None
    accounting_price: float | None = None
    safety_stock: float | None = None
    enabled: bool | None = None
    note: str | None = None


class OfficeItemOut(OfficeItemBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

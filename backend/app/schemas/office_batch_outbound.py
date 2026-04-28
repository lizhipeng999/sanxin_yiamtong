from datetime import datetime

from pydantic import BaseModel


class BatchOutboundLineCreate(BaseModel):
    item_id: int
    quantity: float


class BatchOutboundCreate(BaseModel):
    lines: list[BatchOutboundLineCreate]
    outbound_date: datetime
    note: str | None = None


class BatchOutboundLineOut(BaseModel):
    item_id: int
    item_name: str
    unit: str
    quantity: float
    unit_price: float
    amount: float

    class Config:
        from_attributes = True


class BatchOutboundOut(BaseModel):
    id: int
    created_by_user_id: int | None
    created_by_name: str | None
    outbound_date: datetime
    note: str | None
    created_at: datetime
    lines: list[BatchOutboundLineOut]

    class Config:
        from_attributes = True

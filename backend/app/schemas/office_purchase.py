from datetime import datetime

from pydantic import BaseModel


class OfficePurchaseCreate(BaseModel):
    item_id: int
    purchaser_user_id: int | None = None
    purchase_date: datetime
    quantity: float
    unit_price: float | None = None
    amount: float | None = None
    note: str | None = None


class OfficePurchaseLineCreate(BaseModel):
    item_id: int
    quantity: float
    unit_price: float | None = None


class OfficePurchaseBatchCreate(BaseModel):
    lines: list[OfficePurchaseLineCreate]
    purchase_date: datetime
    note: str | None = None


class OfficePurchaseOut(BaseModel):
    id: int
    item_id: int
    purchaser_user_id: int | None = None
    purchase_date: datetime
    quantity: float
    unit_price: float
    amount: float
    note: str | None = None
    created_by_user_id: int | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class OfficePurchaseRecordWithNames(BaseModel):
    id: int
    item_id: int
    item_name: str
    quantity: float
    unit_price: float
    amount: float
    purchase_date: datetime
    created_by_name: str | None
    created_at: datetime

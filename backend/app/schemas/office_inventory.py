from datetime import datetime

from pydantic import BaseModel


class OfficeStockSnapshotCreate(BaseModel):
    item_id: int
    snapshot_date: datetime
    quantity: float
    note: str | None = None


class OfficeStockSnapshotOut(BaseModel):
    id: int
    item_id: int
    snapshot_date: datetime
    quantity: float
    note: str | None = None
    created_by_user_id: int | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class OfficeCurrentStockOut(BaseModel):
    item_id: int
    item_name: str
    unit: str
    model: str | None = None
    current_stock: float
    safety_stock: float
    needs_restock: bool

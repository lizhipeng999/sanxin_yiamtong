from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text

from app.db.base import Base


class OfficeStockSnapshot(Base):
    __tablename__ = "office_stock_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("office_items.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_date = Column(DateTime, nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    note = Column(Text, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

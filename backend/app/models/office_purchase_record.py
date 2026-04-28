from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class OfficePurchaseRecord(Base):
    __tablename__ = "office_purchase_records"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("office_items.id", ondelete="CASCADE"), nullable=False, index=True)
    purchaser_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    purchase_date = Column(DateTime, nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False, default=0.0)
    amount = Column(Float, nullable=False, default=0.0)
    note = Column(Text, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

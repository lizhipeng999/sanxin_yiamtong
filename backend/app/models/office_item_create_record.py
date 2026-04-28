"""手动新增物品记录：记录新增时间、操作人、物品明细快照。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class OfficeItemCreateRecord(Base):
    __tablename__ = "office_item_create_records"

    id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, nullable=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_name = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)
    item_name = Column(String(255), nullable=False)
    unit = Column(String(32), nullable=False)
    model = Column(String(128), nullable=True)
    price = Column(Float, nullable=False, default=0.0)
    accounting_price = Column(Float, nullable=False, default=0.0)
    safety_stock = Column(Float, nullable=False, default=0.0)
    note = Column(Text, nullable=True)

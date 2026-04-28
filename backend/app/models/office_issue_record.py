from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class OfficeIssueRecord(Base):
    __tablename__ = "office_issue_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("office_batch_outbounds.id", ondelete="SET NULL"), nullable=True, index=True)
    item_id = Column(Integer, ForeignKey("office_items.id", ondelete="CASCADE"), nullable=False, index=True)
    receiver_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    receiver_department_id = Column(String(64), nullable=True, index=True)
    receiver_department_name = Column(String(128), nullable=True)
    issue_date = Column(DateTime, nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False, default=0.0)
    amount = Column(Float, nullable=False, default=0.0)
    note = Column(Text, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

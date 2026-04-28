from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class UniformIssueRecord(Base):
    """工衣领用登记。"""

    __tablename__ = "uniform_issue_records"

    id = Column(Integer, primary_key=True, index=True)
    issue_date = Column(DateTime, nullable=False, index=True)
    receiver_name = Column(String(128), nullable=False)
    receiver_department_name = Column(String(256), nullable=True)
    gender = Column(String(16), nullable=False, index=True)
    size = Column(Integer, nullable=False)
    style = Column(String(16), nullable=False)
    quantity = Column(Integer, nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

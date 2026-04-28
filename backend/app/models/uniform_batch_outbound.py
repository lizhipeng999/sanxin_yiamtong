from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Text

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class UniformBatchOutbound(Base):
    __tablename__ = "uniform_batch_outbounds"

    id = Column(Integer, primary_key=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    outbound_date = Column(DateTime, nullable=False, index=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

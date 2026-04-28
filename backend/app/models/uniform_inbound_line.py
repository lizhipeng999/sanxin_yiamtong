from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class UniformInboundLine(Base):
    """工衣入库明细（单行一条记录）。"""

    __tablename__ = "uniform_inbound_lines"

    id = Column(Integer, primary_key=True, index=True)
    inbound_date = Column(DateTime, nullable=False, index=True)
    gender = Column(String(16), nullable=False, index=True)  # male / female
    size = Column(Integer, nullable=False, index=True)
    style = Column(String(16), nullable=False, index=True)  # short / long
    quantity = Column(Integer, nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

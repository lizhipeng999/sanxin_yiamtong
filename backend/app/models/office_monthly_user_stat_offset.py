from sqlalchemy import Column, Float, Integer, String, UniqueConstraint

from app.db.base import Base


class OfficeMonthlyUserStatOffset(Base):
    """联调/展示用：统计月内个人领用金额展示值 = max(0, 原始合计 - offset_amount)。"""

    __tablename__ = "office_monthly_user_stat_offsets"
    __table_args__ = (UniqueConstraint("stat_month", "user_id", name="uq_office_monthly_user_offset"),)

    id = Column(Integer, primary_key=True, index=True)
    stat_month = Column(String(7), nullable=False, index=True)
    user_id = Column(Integer, nullable=False, index=True)
    offset_amount = Column(Float, nullable=False, default=0.0)

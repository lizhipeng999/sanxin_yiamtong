from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class MeetingRoomBooking(Base):
    """会议室预约：时间段以半小时为粒度，提交时间与借用起止分别记录。"""

    __tablename__ = "meeting_room_bookings"

    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(Integer, nullable=False, index=True)  # 1–4
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    borrower_name = Column(String(128), nullable=True)
    department_id = Column(String(64), nullable=True, index=True)
    department_name = Column(String(128), nullable=True)
    start_at = Column(DateTime, nullable=False, index=True)
    end_at = Column(DateTime, nullable=False, index=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False, index=True)  # 提交时间
    status = Column(String(16), nullable=False, default="active", index=True)  # active | cancelled
    cancelled_at = Column(DateTime, nullable=True)

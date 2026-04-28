from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from app.db.base import Base


class SeatAssignment(Base):
    """电子工位与 users.ding_userid 的绑定（可覆盖前端默认配置）。"""

    __tablename__ = "seat_assignments"
    __table_args__ = (UniqueConstraint("seat_slot_key", name="uq_seat_assignments_slot"),)

    id = Column(Integer, primary_key=True, index=True)
    seat_slot_key = Column(String(64), nullable=False, index=True)
    ding_userid = Column(String(64), nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

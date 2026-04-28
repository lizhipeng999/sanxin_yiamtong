from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String

from app.db.base import Base


class MaintenanceOverdueNotifyTarget(Base):
    """维修超期（3天）提醒目标人配置（单条记录）。"""

    __tablename__ = "maintenance_overdue_notify_targets"

    id = Column(Integer, primary_key=True, index=True)
    ding_userid = Column(String(64), nullable=False, index=True)
    threshold_minutes = Column(Integer, nullable=False, default=4320)
    poll_interval_minutes = Column(Integer, nullable=False, default=10)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False, onupdate=datetime.utcnow)

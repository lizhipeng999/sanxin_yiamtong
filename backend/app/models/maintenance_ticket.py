from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.db.base import Base


class MaintenanceTicket(Base):
    """设备/办公维修工单底表。"""

    __tablename__ = "maintenance_tickets"

    id = Column(Integer, primary_key=True, index=True)

    applicant_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    applicant_name = Column(String(128), nullable=False)
    applicant_department = Column(String(256), nullable=True)

    floor = Column(String(128), nullable=False)
    seat_number = Column(String(128), nullable=False)
    # 与电子卡位图工位 slot 一致（如 desk-10f-seat-a1），用于地图「待维修」态；可为空（历史工单或手填无法绑定位）
    seat_slot_key = Column(String(128), nullable=True, index=True)
    fault_description = Column(Text, nullable=False)
    expected_repair_at = Column(DateTime, nullable=False)

    # open | awaiting_rating | closed
    status = Column(String(32), nullable=False, index=True, default="open")

    handler_result = Column(Text, nullable=True)
    handled_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    handled_at = Column(DateTime, nullable=True)

    rating = Column(Integer, nullable=True)
    rated_at = Column(DateTime, nullable=True)
    rating_comment = Column(Text, nullable=True)
    overdue_3d_notified_at = Column(DateTime, nullable=True)

    # it = IT 报修；daily = 日常维修（业务分流，共用表结构）
    channel = Column(String(16), nullable=False, index=True, default="it")

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

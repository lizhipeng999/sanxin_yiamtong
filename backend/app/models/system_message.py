from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from app.db.base import Base
from app.utils.china_time import now_cn_naive


class SystemMessage(Base):
    __tablename__ = "system_messages"
    __table_args__ = (
        UniqueConstraint("warning_record_id", "receiver_user_id", name="uq_system_messages_warning_receiver"),
    )

    id = Column(Integer, primary_key=True, index=True)
    receiver_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    message_type = Column(String(64), nullable=False, default="system")
    related_type = Column(String(64), nullable=True)
    related_id = Column(Integer, nullable=True)
    warning_record_id = Column(Integer, ForeignKey("office_warning_records.id", ondelete="SET NULL"), nullable=True)
    is_read = Column(Boolean, nullable=False, default=False)
    read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now_cn_naive, nullable=False)

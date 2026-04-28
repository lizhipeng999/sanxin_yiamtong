from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, UniqueConstraint

from app.db.base import Base


class OfficeWarningRecord(Base):
    __tablename__ = "office_warning_records"
    __table_args__ = (
        UniqueConstraint("department_id", "stat_month", "warning_type", name="uq_office_warning_dept_month_type"),
    )

    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(String(64), nullable=False, index=True)
    department_name = Column(String(128), nullable=True)
    stat_month = Column(String(7), nullable=False, index=True)
    warning_type = Column(String(64), nullable=False, default="dept_month_avg_exceeded")
    total_amount = Column(Float, nullable=False, default=0.0)
    user_count = Column(Integer, nullable=False, default=0)
    avg_amount = Column(Float, nullable=False, default=0.0)
    threshold_amount = Column(Float, nullable=False, default=30.0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

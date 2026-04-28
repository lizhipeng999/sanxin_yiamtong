from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, UniqueConstraint

from app.db.base import Base


class OfficeItem(Base):
    __tablename__ = "office_items"
    __table_args__ = (
        UniqueConstraint("name", "model", name="uq_office_items_name_model"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    unit = Column(String(32), nullable=False)
    model = Column(String(128), nullable=True, default="/")
    price = Column(Float, nullable=False, default=0.0)
    accounting_price = Column(Float, nullable=False, default=0.0)
    safety_stock = Column(Float, nullable=False, default=0.0)
    enabled = Column(Boolean, nullable=False, default=True)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

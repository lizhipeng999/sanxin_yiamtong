from sqlalchemy import Column, ForeignKey, Integer, String

from app.db.base import Base


class UniformBatchOutboundLine(Base):
    __tablename__ = "uniform_batch_outbound_lines"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("uniform_batch_outbounds.id", ondelete="CASCADE"), nullable=False, index=True)
    gender = Column(String(16), nullable=False)
    size = Column(Integer, nullable=False)
    style = Column(String(16), nullable=False)
    quantity = Column(Integer, nullable=False)

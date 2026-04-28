from datetime import date, datetime

from sqlalchemy import Column, Date, DateTime, Integer, String, UniqueConstraint

from app.db.base import Base


class FireEquipment(Base):
    __tablename__ = "fire_equipments"
    __table_args__ = (
        UniqueConstraint("marker_name", "component_key", name="uq_fire_equipments_marker_component"),
    )

    id = Column(Integer, primary_key=True, index=True)
    # 设备名称（例如：11F-A区灭火器01）
    name = Column(String(128), nullable=False)
    # 设备类型：灭火器 / 消防栓
    equipment_type = Column(String(32), nullable=False, index=True)
    # 点位名称（与 3D 场景 markerName 对应）
    marker_name = Column(String(128), nullable=False, index=True)
    # 消火栓子项：软管盘、水管、灭火器1–3；灭火器整件固定为空字符串
    component_key = Column(String(32), nullable=False, default="", server_default="")
    # 位置描述（便于人工检索）
    location = Column(String(255), nullable=False)
    # 生产日期
    production_date = Column(Date, nullable=False)
    # 质保到期日
    # 软管盘子项可不填；其余须填
    warranty_until = Column(Date, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

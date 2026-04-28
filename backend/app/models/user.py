from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from app.db.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("ding_userid", name="uq_users_ding_userid"),
    )

    id = Column(Integer, primary_key=True, index=True)

    # 钉钉 userid，作为用户唯一标识
    ding_userid = Column(String(64), nullable=False, index=True)
    # 展示姓名
    name = Column(String(128), nullable=True)
    # 手机号
    mobile = Column(String(32), nullable=True)
    # 头像 URL（钉钉）
    avatar = Column(String(512), nullable=True)
    # 部门与职位（每次登录时从钉钉同步）
    department_id = Column(String(64), nullable=True)
    department_name = Column(String(128), nullable=True)
    position = Column(String(128), nullable=True)
    political_affiliation = Column(String(128), nullable=True)
    cadre = Column(String(64), nullable=True)
    internal_phone = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)



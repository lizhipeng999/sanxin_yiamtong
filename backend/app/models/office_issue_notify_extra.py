from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from app.db.base import Base


class OfficeIssueNotifyExtra(Base):
    """领用登记钉钉通知：在 .env 配置名单之外，由管理员追加的接收人（ding_userid）。"""

    __tablename__ = "office_issue_notify_extras"
    __table_args__ = (UniqueConstraint("ding_userid", name="uq_office_issue_notify_ding_userid"),)

    id = Column(Integer, primary_key=True, index=True)
    ding_userid = Column(String(64), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

"""领用登记提交成功后，向指定钉钉用户发送工作通知（可选）。"""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ding_client import send_work_notification_text
from app.services.office_issue_notify_service import get_merged_notify_ding_userids

logger = logging.getLogger(__name__)


def _format_time(dt: datetime) -> str:
    try:
        sh = ZoneInfo("Asia/Shanghai")
        if dt.tzinfo is None:
            # 前端传无时区时间：按“北京时间”理解（与时间选择框一致）
            dt = dt.replace(tzinfo=sh)
        return dt.astimezone(sh).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(dt)


async def notify_issue_submitted(
    *,
    db: AsyncSession,
    department_name: str | None,
    person_name: str | None,
    items_detail: str,
    issue_time: datetime,
) -> None:
    """
    文案：
    「xx部门的xx，发起了领用xxx，请做好准备。发起时间：yyyy-mm-dd hh:mm」
    """
    s = get_settings()
    if s.dingtalk_agent_id is None:
        return
    userids = await get_merged_notify_ding_userids(db)
    if not userids:
        return

    dept = (department_name or "").strip() or "未识别部门"
    name = (person_name or "").strip() or "未知"
    detail = (items_detail or "").strip() or "办公用品"
    content = f"{dept}的{name}，发起了领用{detail}，请做好准备。发起时间：{_format_time(issue_time)}"
    try:
        await send_work_notification_text(userids, content, agent_id=int(s.dingtalk_agent_id))
    except Exception as exc:
        logger.warning("DingTalk issue notification failed (ignored): %s", exc)


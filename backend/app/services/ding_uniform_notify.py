"""工衣领用提交成功后，向指定钉钉用户发送工作通知（可选）。"""

from __future__ import annotations

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ding_client import send_work_notification_text
from app.services.uniform_issue_notify_service import get_merged_uniform_issue_notify_ding_userids

logger = logging.getLogger(__name__)


def _format_time(dt: datetime) -> str:
    try:
        sh = ZoneInfo("Asia/Shanghai")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=sh)
        return dt.astimezone(sh).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(dt)


def _gender_cn(g: str) -> str:
    return "女工衣" if g == "female" else "男工衣"


def _style_cn(s: str) -> str:
    return "长袖" if s == "long" else "短袖"


async def notify_uniform_issue_submitted(
    *,
    db: AsyncSession,
    department_name: str | None,
    person_name: str | None,
    gender: str,
    size: int,
    style: str,
    quantity: int,
    issue_time: datetime,
) -> None:
    """
    工衣领用提醒（与办公领用区分配置项）。
    文案示例：工衣领用｜研发部的张三，领用了女工衣、38码、短袖 2 件。领用时间：2026-03-28 14:30
    """
    s = get_settings()
    if s.dingtalk_agent_id is None:
        return
    userids = await get_merged_uniform_issue_notify_ding_userids(db)
    if not userids:
        return

    dept = (department_name or "").strip() or "未填写部门"
    name = (person_name or "").strip() or "未知"
    g_label = _gender_cn(gender)
    st_label = _style_cn(style)
    content = (
        f"工衣领用｜{dept}的{name}，领用了{g_label}、{size}码、{st_label} {quantity} 件。"
        f"领用时间：{_format_time(issue_time)}"
    )
    try:
        await send_work_notification_text(userids, content, agent_id=int(s.dingtalk_agent_id))
    except Exception as exc:
        logger.warning("DingTalk uniform issue notification failed (ignored): %s", exc)


async def notify_uniform_issues_batch_submitted(
    *,
    db: AsyncSession,
    department_name: str | None,
    person_name: str | None,
    lines: list[tuple[str, int, str, int]],
    issue_time: datetime,
) -> None:
    """多条工衣领用合并为一条钉钉通知（lines: gender, size, style, quantity）。"""
    if not lines:
        return
    s = get_settings()
    if s.dingtalk_agent_id is None:
        return
    userids = await get_merged_uniform_issue_notify_ding_userids(db)
    if not userids:
        return

    dept = (department_name or "").strip() or "未填写部门"
    name = (person_name or "").strip() or "未知"
    parts: list[str] = []
    for gender, size, style, quantity in lines:
        g_label = _gender_cn(gender)
        st_label = _style_cn(style)
        parts.append(f"· {g_label}、{size}码、{st_label} {quantity} 件")
    body = "\n".join(parts)
    content = f"工衣领用｜{dept}的{name}：\n{body}\n领用时间：{_format_time(issue_time)}"
    try:
        await send_work_notification_text(userids, content, agent_id=int(s.dingtalk_agent_id))
    except Exception as exc:
        logger.warning("DingTalk uniform batch issue notification failed (ignored): %s", exc)

from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.ding_client import send_work_notification_text
from app.models.maintenance_ticket import MaintenanceTicket
from app.services.maintenance_notify_service import (
    get_merged_repair_notify_ding_userids,
    get_overdue_notify_target_detail,
)

logger = logging.getLogger(__name__)


def _format_time(dt: datetime) -> str:
    """库内时间为 UTC naive，展示为北京时间。"""
    try:
        sh = ZoneInfo("Asia/Shanghai")
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(sh).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(dt)


async def notify_repair_ticket_created(
    *,
    db: AsyncSession,
    ticket_id: int,
    applicant_name: str,
    floor: str,
    seat_number: str,
    fault_summary: str,
    expected_repair_at: datetime,
    channel: str = "it",
) -> None:
    s = get_settings()
    if s.dingtalk_agent_id is None:
        return
    userids = await get_merged_repair_notify_ding_userids(db, channel=channel)
    if not userids:
        return

    name = (applicant_name or "").strip() or "员工"
    fault = (fault_summary or "").strip()
    if len(fault) > 120:
        fault = fault[:117] + "…"
    ch = (channel or "it").strip().lower()
    if ch == "daily":
        type_label = "日常维修"
        app_hint = "「设备/办公维修 → 日常维修消息」"
    else:
        type_label = "IT 报修"
        app_hint = "「设备/办公维修 → IT 维修消息」"
    content = (
        f"【{type_label}工单 #{ticket_id}】{name} 提交报修\n"
        f"位置：{floor} / {seat_number}\n"
        f"期望维修：{_format_time(expected_repair_at)}\n"
        f"故障：{fault or '—'}\n请在应用中{app_hint}处理。"
    )
    try:
        await send_work_notification_text(userids, content, agent_id=int(s.dingtalk_agent_id))
    except Exception as exc:
        logger.warning("DingTalk repair ticket notification failed (ignored): %s", exc)


def _beijing_inclusive_natural_days_since(created_at: datetime, now_utc: datetime | None = None) -> int:
    """按北京时间计算自然日（含提交当日）：同日=1，每跨 0 点 +1。"""
    sh = ZoneInfo("Asia/Shanghai")
    ref = now_utc or datetime.utcnow()
    created_utc = created_at.replace(tzinfo=timezone.utc) if created_at.tzinfo is None else created_at.astimezone(timezone.utc)
    ref_utc = ref.replace(tzinfo=timezone.utc) if ref.tzinfo is None else ref.astimezone(timezone.utc)
    c_date = created_utc.astimezone(sh).date()
    n_date = ref_utc.astimezone(sh).date()
    return (n_date - c_date).days + 1


async def notify_repair_ticket_overdue_3d(db: AsyncSession) -> int:
    """
    自动提醒：未完成工单达到阈值后推送给配置 ding_userid。
    使用 overdue_3d_notified_at 做去重，确保每张工单仅提醒一次。
    """
    s = get_settings()
    if s.dingtalk_agent_id is None:
        return 0
    target = await get_overdue_notify_target_detail(db)
    ding_userid = str(target.get("ding_userid") or "").strip()
    threshold_minutes = int(target.get("threshold_minutes") or 4320)
    if threshold_minutes < 1:
        threshold_minutes = 4320
    if not ding_userid:
        return 0

    stmt = (
        select(MaintenanceTicket)
        .where(
            MaintenanceTicket.status.in_(["open", "awaiting_rating"]),
            MaintenanceTicket.overdue_3d_notified_at.is_(None),
        )
        .order_by(MaintenanceTicket.id.asc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    if not rows:
        return 0

    pushed = 0
    now_utc = datetime.utcnow()
    for row in rows:
        age_mins = int((now_utc - row.created_at).total_seconds() // 60)
        if age_mins < threshold_minutes:
            continue
        days = _beijing_inclusive_natural_days_since(row.created_at, now_utc=now_utc)
        ch = (row.channel or "it").strip().lower()
        type_label = "日常维修" if ch == "daily" else "IT 报修"
        app_hint = "「设备/办公维修 → 所有工单概览」"
        fault = (row.fault_description or "").strip()
        if len(fault) > 120:
            fault = fault[:117] + "…"
        content = (
            f"【超期提醒｜{type_label}工单 #{row.id}】\n"
            f"当前状态：{row.status}\n"
            f"提交人：{(row.applicant_name or '').strip() or '员工'}\n"
            f"位置：{row.floor} / {row.seat_number}\n"
            f"提交时间：{_format_time(row.created_at)}\n"
            f"未完成时长：约 {age_mins} 分钟\n"
            f"已满自然日：第 {days} 天（含提交日）\n"
            f"故障：{fault or '—'}\n"
            f"请在应用中{app_hint}跟进处理。"
        )
        try:
            await send_work_notification_text([ding_userid], content, agent_id=int(s.dingtalk_agent_id))
        except Exception as exc:
            logger.warning("DingTalk overdue repair notification failed for ticket %s: %s", row.id, exc)
            continue
        row.overdue_3d_notified_at = datetime.utcnow()
        row.updated_at = datetime.utcnow()
        pushed += 1

    if pushed > 0:
        await db.commit()
    return pushed

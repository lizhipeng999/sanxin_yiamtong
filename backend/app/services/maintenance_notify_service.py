from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.maintenance_notify_extra import MaintenanceNotifyExtra
from app.models.maintenance_overdue_notify_target import MaintenanceOverdueNotifyTarget
from app.models.user import User

DEFAULT_OVERDUE_NOTIFY_DING_USERID = "01120121481926268387"
DEFAULT_OVERDUE_NOTIFY_THRESHOLD_MINUTES = 4320  # 3 天
DEFAULT_OVERDUE_NOTIFY_POLL_INTERVAL_MINUTES = 10


def _parse_userids(raw: str | None) -> list[str]:
    if not raw or not str(raw).strip():
        return []
    return [x.strip() for x in str(raw).split(",") if x.strip()]


def get_env_repair_notify_userids_ordered(channel: str | None = None) -> list[str]:
    """
    读取维修通知收件人（按渠道）：
    - IT: DINGTALK_REPAIR_NOTIFY_USERID_IT
    - 日常: DINGTALK_REPAIR_NOTIFY_USERID_DAILY
    - 兼容旧配置：若对应渠道未配置，则回退 DINGTALK_REPAIR_NOTIFY_USERID
    """
    s = get_settings()
    ch = (channel or "it").strip().lower()
    if ch == "daily":
        return _parse_userids(s.dingtalk_repair_notify_userid_daily) or _parse_userids(s.dingtalk_repair_notify_userid)
    return _parse_userids(s.dingtalk_repair_notify_userid_it) or _parse_userids(s.dingtalk_repair_notify_userid)


async def list_extra_ding_userids_from_db(db: AsyncSession) -> list[str]:
    r = await db.execute(select(MaintenanceNotifyExtra.ding_userid).order_by(MaintenanceNotifyExtra.id.asc()))
    return [row[0] for row in r.all()]


async def get_merged_repair_notify_ding_userids(db: AsyncSession, channel: str | None = None) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in get_env_repair_notify_userids_ordered(channel):
        if x not in seen:
            seen.add(x)
            out.append(x)
    for x in await list_extra_ding_userids_from_db(db):
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


async def get_user_by_ding_userid(db: AsyncSession, ding_userid: str) -> User | None:
    ding_userid = (ding_userid or "").strip()
    if not ding_userid:
        return None
    r = await db.execute(select(User).where(User.ding_userid == ding_userid))
    return r.scalar_one_or_none()


async def list_notify_recipient_details(db: AsyncSession, channel: str | None = None) -> list[dict]:
    ch = (channel or "it").strip().lower()
    env_set = set(get_env_repair_notify_userids_ordered(ch))
    merged = await get_merged_repair_notify_ding_userids(db, ch)
    rows: list[dict] = []
    for ding in merged:
        source = "env" if ding in env_set else "database"
        u = await get_user_by_ding_userid(db, ding)
        rows.append(
            {
                "ding_userid": ding,
                "name": u.name if u else None,
                "department_name": u.department_name if u else None,
                "position": u.position if u else None,
                "source": source,
            }
        )
    return rows


async def add_notify_extras(db: AsyncSession, ding_userids: list[str]) -> int:
    normalized: list[str] = []
    seen: set[str] = set()
    for x in ding_userids:
        t = (x or "").strip()
        if not t or t in seen:
            continue
        seen.add(t)
        normalized.append(t)
    if not normalized:
        raise ValueError("请至少选择一个钉钉账号")

    merged_set = set(await get_merged_repair_notify_ding_userids(db, "it")) | set(
        await get_merged_repair_notify_ding_userids(db, "daily")
    )
    dupes = [t for t in normalized if t in merged_set]
    if dupes:
        raise ValueError("以下账号已在通知名单中，已取消本次提交：" + "、".join(dupes))

    for t in normalized:
        u = await get_user_by_ding_userid(db, t)
        if u is None:
            raise ValueError(f"系统中不存在 ding_userid：{t}")

    for t in normalized:
        db.add(MaintenanceNotifyExtra(ding_userid=t))
    await db.commit()
    return len(normalized)


async def remove_notify_extra(db: AsyncSession, ding_userid: str) -> None:
    t = (ding_userid or "").strip()
    if not t:
        raise ValueError("无效的 ding_userid")

    stmt = select(MaintenanceNotifyExtra).where(MaintenanceNotifyExtra.ding_userid == t)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        env_set = set(get_env_repair_notify_userids_ordered("it")) | set(get_env_repair_notify_userids_ordered("daily"))
        if t in env_set:
            raise ValueError(
                "该人员仅配置在环境变量 DINGTALK_REPAIR_NOTIFY_USERID_IT / "
                "DINGTALK_REPAIR_NOTIFY_USERID_DAILY / DINGTALK_REPAIR_NOTIFY_USERID 中，"
                "请在服务器 .env 中修改并重启后端后才能移除。"
            )
        raise ValueError("该钉钉账号不在追加名单中（可能已删除）。")

    await db.delete(row)
    await db.commit()


async def get_overdue_notify_target_detail(db: AsyncSession) -> dict:
    stmt = select(MaintenanceOverdueNotifyTarget).order_by(MaintenanceOverdueNotifyTarget.id.asc())
    row = (await db.execute(stmt)).scalars().first()
    if row is None:
        ding_userid = DEFAULT_OVERDUE_NOTIFY_DING_USERID
        threshold_minutes = DEFAULT_OVERDUE_NOTIFY_THRESHOLD_MINUTES
        poll_interval_minutes = DEFAULT_OVERDUE_NOTIFY_POLL_INTERVAL_MINUTES
        source = "default"
    else:
        ding_userid = (row.ding_userid or "").strip() or DEFAULT_OVERDUE_NOTIFY_DING_USERID
        threshold_minutes = int(row.threshold_minutes or DEFAULT_OVERDUE_NOTIFY_THRESHOLD_MINUTES)
        poll_interval_minutes = int(row.poll_interval_minutes or DEFAULT_OVERDUE_NOTIFY_POLL_INTERVAL_MINUTES)
        source = "database"
    u = await get_user_by_ding_userid(db, ding_userid)
    return {
        "ding_userid": ding_userid,
        "name": u.name if u else None,
        "department_name": u.department_name if u else None,
        "position": u.position if u else None,
        "threshold_minutes": threshold_minutes,
        "poll_interval_minutes": poll_interval_minutes,
        "source": source,
    }


async def set_overdue_notify_target(
    db: AsyncSession, ding_userid: str, threshold_minutes: int, poll_interval_minutes: int
) -> dict:
    t = (ding_userid or "").strip()
    if not t:
        raise ValueError("ding_userid 不能为空")
    if threshold_minutes < 1:
        raise ValueError("提醒阈值必须大于 0 分钟")
    if poll_interval_minutes < 1:
        raise ValueError("巡查间隔必须大于 0 分钟")
    u = await get_user_by_ding_userid(db, t)
    if u is None:
        raise ValueError("未找到该钉钉用户（请确认已同步到系统）")
    stmt = select(MaintenanceOverdueNotifyTarget).order_by(MaintenanceOverdueNotifyTarget.id.asc())
    row = (await db.execute(stmt)).scalars().first()
    if row is None:
        row = MaintenanceOverdueNotifyTarget(
            ding_userid=t,
            threshold_minutes=int(threshold_minutes),
            poll_interval_minutes=int(poll_interval_minutes),
        )
        db.add(row)
    else:
        row.ding_userid = t
        row.threshold_minutes = int(threshold_minutes)
        row.poll_interval_minutes = int(poll_interval_minutes)
    await db.commit()
    return {
        "ding_userid": t,
        "name": u.name,
        "department_name": u.department_name,
        "position": u.position,
        "threshold_minutes": int(threshold_minutes),
        "poll_interval_minutes": int(poll_interval_minutes),
        "source": "database",
    }


async def get_overdue_notify_poll_interval_seconds(db: AsyncSession) -> int:
    d = await get_overdue_notify_target_detail(db)
    mins = int(d.get("poll_interval_minutes") or DEFAULT_OVERDUE_NOTIFY_POLL_INTERVAL_MINUTES)
    if mins < 1:
        mins = DEFAULT_OVERDUE_NOTIFY_POLL_INTERVAL_MINUTES
    return mins * 60

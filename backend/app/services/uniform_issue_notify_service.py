from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.uniform_issue_notify_extra import UniformIssueNotifyExtra
from app.models.user import User


def _parse_userids(raw: str | None) -> list[str]:
    if not raw or not str(raw).strip():
        return []
    return [x.strip() for x in str(raw).split(",") if x.strip()]


def get_env_uniform_issue_notify_userids_ordered() -> list[str]:
    s = get_settings()
    default_raw = s.dingtalk_uniform_default_notify_userid
    if default_raw and str(default_raw).strip():
        return _parse_userids(default_raw)
    return _parse_userids(s.dingtalk_uniform_issue_notify_userid)


async def list_extra_ding_userids_from_db(db: AsyncSession) -> list[str]:
    r = await db.execute(
        select(UniformIssueNotifyExtra.ding_userid).order_by(UniformIssueNotifyExtra.id.asc())
    )
    return [row[0] for row in r.all()]


async def get_merged_uniform_issue_notify_ding_userids(db: AsyncSession) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in get_env_uniform_issue_notify_userids_ordered():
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


async def list_notify_recipient_details(db: AsyncSession) -> list[dict]:
    env_set = set(get_env_uniform_issue_notify_userids_ordered())
    merged = await get_merged_uniform_issue_notify_ding_userids(db)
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

    merged_set = set(await get_merged_uniform_issue_notify_ding_userids(db))
    dupes = [t for t in normalized if t in merged_set]
    if dupes:
        raise ValueError("以下账号已在通知名单中，已取消本次提交：" + "、".join(dupes))

    for t in normalized:
        u = await get_user_by_ding_userid(db, t)
        if u is None:
            raise ValueError(f"系统中不存在 ding_userid：{t}")

    for t in normalized:
        db.add(UniformIssueNotifyExtra(ding_userid=t))
    await db.commit()
    return len(normalized)


async def remove_notify_extra(db: AsyncSession, ding_userid: str) -> None:
    t = (ding_userid or "").strip()
    if not t:
        raise ValueError("无效的 ding_userid")

    stmt = select(UniformIssueNotifyExtra).where(UniformIssueNotifyExtra.ding_userid == t)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        env_set = set(get_env_uniform_issue_notify_userids_ordered())
        if t in env_set:
            raise ValueError(
                "该人员仅配置在环境变量 DINGTALK_UNIFORM_DEFAULT_NOTIFY_USERID 或 "
                "DINGTALK_UNIFORM_ISSUE_NOTIFY_USERID 中，请在服务器 .env 中修改并重启后端后才能移除。"
            )
        raise ValueError("该钉钉账号不在追加名单中（可能已删除）。")

    await db.delete(row)
    await db.commit()

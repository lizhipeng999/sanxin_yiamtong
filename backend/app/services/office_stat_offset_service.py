from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_issue_record import OfficeIssueRecord
from app.models.office_monthly_dept_stat_offset import OfficeMonthlyDeptStatOffset
from app.models.office_monthly_user_stat_offset import OfficeMonthlyUserStatOffset
from app.models.office_warning_record import OfficeWarningRecord
from app.models.system_message import SystemMessage
from app.models.user import User
from app.services.office_warning_service import WARNING_TYPE_DEPT_MONTH_AVG
from app.services.office_stats_service import normalize_stat_month, stat_month_range


async def _raw_user_month_sum(db: AsyncSession, user_id: int, start: datetime, end: datetime) -> float:
    stmt = (
        select(func.coalesce(func.sum(OfficeIssueRecord.amount), 0))
        .where(
            OfficeIssueRecord.receiver_user_id == user_id,
            OfficeIssueRecord.issue_date >= start,
            OfficeIssueRecord.issue_date < end,
        )
    )
    r = await db.execute(stmt)
    return float(r.scalar() or 0)


async def _raw_dept_month_sum(db: AsyncSession, department_id: str, start: datetime, end: datetime) -> float:
    stmt = (
        select(func.coalesce(func.sum(OfficeIssueRecord.amount), 0))
        .where(
            OfficeIssueRecord.receiver_department_id == department_id,
            OfficeIssueRecord.issue_date >= start,
            OfficeIssueRecord.issue_date < end,
        )
    )
    r = await db.execute(stmt)
    return float(r.scalar() or 0)


async def _upsert_user_offset(db: AsyncSession, stat_month: str, user_id: int, offset_amount: float) -> None:
    stmt = select(OfficeMonthlyUserStatOffset).where(
        OfficeMonthlyUserStatOffset.stat_month == stat_month,
        OfficeMonthlyUserStatOffset.user_id == user_id,
    )
    r = await db.execute(stmt)
    row = r.scalar_one_or_none()
    if row is None:
        db.add(
            OfficeMonthlyUserStatOffset(
                stat_month=stat_month,
                user_id=user_id,
                offset_amount=offset_amount,
            )
        )
    else:
        row.offset_amount = offset_amount


async def _upsert_dept_offset(db: AsyncSession, stat_month: str, department_id: str, offset_amount: float) -> None:
    stmt = select(OfficeMonthlyDeptStatOffset).where(
        OfficeMonthlyDeptStatOffset.stat_month == stat_month,
        OfficeMonthlyDeptStatOffset.department_id == department_id,
    )
    r = await db.execute(stmt)
    row = r.scalar_one_or_none()
    if row is None:
        db.add(
            OfficeMonthlyDeptStatOffset(
                stat_month=stat_month,
                department_id=department_id,
                offset_amount=offset_amount,
            )
        )
    else:
        row.offset_amount = offset_amount


async def clear_dept_month_warnings_and_messages(
    db: AsyncSession,
    *,
    stat_month: str,
    department_id: str,
) -> int:
    """删除该部门该统计月的「人均超标」预警记录及关联系统消息。返回删除的预警条数。"""
    wid_stmt = select(OfficeWarningRecord.id).where(
        OfficeWarningRecord.department_id == department_id,
        OfficeWarningRecord.stat_month == stat_month,
        OfficeWarningRecord.warning_type == WARNING_TYPE_DEPT_MONTH_AVG,
    )
    wres = await db.execute(wid_stmt)
    ids = [int(x) for x in wres.scalars().all()]
    if not ids:
        return 0
    await db.execute(delete(SystemMessage).where(SystemMessage.warning_record_id.in_(ids)))
    await db.execute(delete(OfficeWarningRecord).where(OfficeWarningRecord.id.in_(ids)))
    return len(ids)


async def reset_department_monthly_display_to_zero(
    db: AsyncSession,
    *,
    stat_month: str | None,
    department_id: str | None,
    department_name: str | None,
) -> dict:
    """
    不删除领用记录：把指定部门在统计月内的「展示用」个人合计、部门合计归零基准设为当前原始合计，
    之后新领用/批量出库会在新合计上继续累加显示。
    """
    month = normalize_stat_month(stat_month)
    start, end = stat_month_range(month)

    canonical_dept_id: str | None = None
    users: list[User] = []

    if department_id and str(department_id).strip():
        canonical_dept_id = str(department_id).strip()
        ures = await db.execute(select(User).where(User.department_id == canonical_dept_id))
        users = list(ures.scalars().all())
    elif department_name and str(department_name).strip():
        name = str(department_name).strip()
        ures = await db.execute(select(User).where(User.department_name == name))
        users = list(ures.scalars().all())
        if not users:
            ures = await db.execute(select(User).where(User.department_name.ilike(f"%{name}%")))
            users = list(ures.scalars().all())
        if not users:
            raise ValueError("未找到匹配部门名称的用户")
        dept_ids = {u.department_id for u in users if u.department_id}
        if len(dept_ids) > 1:
            raise ValueError("部门名称匹配到多个不同 department_id，请改用「部门 ID」精确指定")
        canonical_dept_id = next((u.department_id for u in users if u.department_id), None)
        if not canonical_dept_id:
            raise ValueError("匹配到的用户未设置 department_id，无法与领用记录中的部门关联")
    else:
        raise ValueError("请提供 department_id 或 department_name")

    for u in users:
        raw_u = await _raw_user_month_sum(db, int(u.id), start, end)
        await _upsert_user_offset(db, month, int(u.id), raw_u)

    raw_d = await _raw_dept_month_sum(db, canonical_dept_id, start, end)
    await _upsert_dept_offset(db, month, canonical_dept_id, raw_d)

    cleared = await clear_dept_month_warnings_and_messages(db, stat_month=month, department_id=canonical_dept_id)

    await db.commit()

    return {
        "stat_month": month,
        "department_id": canonical_dept_id,
        "department_name": next((u.department_name for u in users if u.department_name), None),
        "users_offset_updated": len(users),
        "dept_offset_amount": raw_d,
        "warning_records_cleared": cleared,
    }

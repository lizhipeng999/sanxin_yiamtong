from collections import defaultdict
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_issue_record import OfficeIssueRecord
from app.models.office_monthly_dept_stat_offset import OfficeMonthlyDeptStatOffset
from app.models.office_monthly_user_stat_offset import OfficeMonthlyUserStatOffset
from app.models.user import User
from app.schemas.office_warning import DepartmentMonthlyStatOut


def normalize_stat_month(stat_month: str | None) -> str:
    if stat_month:
        return stat_month
    # 统计月份按北京时间
    from app.utils.china_time import now_cn_naive
    return now_cn_naive().strftime("%Y-%m")


def stat_month_range(stat_month: str) -> tuple[datetime, datetime]:
    start = datetime.strptime(stat_month + "-01", "%Y-%m-%d")
    if start.month == 12:
        end = datetime(start.year + 1, 1, 1)
    else:
        end = datetime(start.year, start.month + 1, 1)
    return start, end


async def get_department_monthly_stats(
    db: AsyncSession,
    stat_month: str | None = None,
    threshold_amount: float = 30.0,
) -> list[DepartmentMonthlyStatOut]:
    month = normalize_stat_month(stat_month)
    start, end = stat_month_range(month)

    issue_stmt = (
        select(
            OfficeIssueRecord.receiver_department_id,
            OfficeIssueRecord.receiver_department_name,
            func.sum(OfficeIssueRecord.amount),
        )
        .where(
            OfficeIssueRecord.issue_date >= start,
            OfficeIssueRecord.issue_date < end,
            OfficeIssueRecord.receiver_department_id.is_not(None),
        )
        .group_by(OfficeIssueRecord.receiver_department_id, OfficeIssueRecord.receiver_department_name)
    )
    issue_result = await db.execute(issue_stmt)
    issue_rows = issue_result.all()

    dept_ids_for_offset = [row[0] for row in issue_rows if row[0]]
    offset_map: dict[str, float] = {}
    if dept_ids_for_offset:
        off_stmt = select(OfficeMonthlyDeptStatOffset.department_id, OfficeMonthlyDeptStatOffset.offset_amount).where(
            OfficeMonthlyDeptStatOffset.stat_month == month,
            OfficeMonthlyDeptStatOffset.department_id.in_(dept_ids_for_offset),
        )
        off_res = await db.execute(off_stmt)
        offset_map = {str(did): float(amt or 0) for did, amt in off_res.all()}

    user_count_stmt = (
        select(User.department_id, func.count(User.id))
        .where(User.department_id.is_not(None))
        .group_by(User.department_id)
    )
    user_count_result = await db.execute(user_count_stmt)
    user_count_map = {dept_id: int(count) for dept_id, count in user_count_result.all()}

    stats: list[DepartmentMonthlyStatOut] = []
    for department_id, department_name, total_amount in issue_rows:
        raw_total = float(total_amount or 0.0)
        off = offset_map.get(str(department_id), 0.0) if department_id else 0.0
        total = max(0.0, raw_total - off)
        user_count = user_count_map.get(department_id, 0)
        avg_amount = total / user_count if user_count > 0 else 0.0
        stats.append(
            DepartmentMonthlyStatOut(
                department_id=department_id,
                department_name=department_name,
                stat_month=month,
                total_amount=total,
                user_count=user_count,
                avg_amount=avg_amount,
                threshold_amount=threshold_amount,
                exceeded=avg_amount > threshold_amount,
            )
        )
    stats.sort(key=lambda x: x.avg_amount, reverse=True)
    return stats


async def get_my_monthly_amount(
    db: AsyncSession,
    user_id: int,
    stat_month: str | None = None,
) -> float:
    """获取当前用户本月领用金额合计。"""
    month = normalize_stat_month(stat_month)
    start, end = stat_month_range(month)
    stmt = (
        select(func.coalesce(func.sum(OfficeIssueRecord.amount), 0))
        .where(
            OfficeIssueRecord.receiver_user_id == user_id,
            OfficeIssueRecord.issue_date >= start,
            OfficeIssueRecord.issue_date < end,
        )
    )
    result = await db.execute(stmt)
    raw = float(result.scalar() or 0)
    off_stmt = select(OfficeMonthlyUserStatOffset.offset_amount).where(
        OfficeMonthlyUserStatOffset.stat_month == month,
        OfficeMonthlyUserStatOffset.user_id == user_id,
    )
    off_res = await db.execute(off_stmt)
    off_val = float(off_res.scalar() or 0)
    return max(0.0, raw - off_val)


async def get_my_department_user_count(
    db: AsyncSession,
    department_id: str | None = None,
    department_name: str | None = None,
) -> int:
    """获取指定部门的人数（基于 User 表）。优先用 department_id，其次 department_name。"""
    if department_id:
        stmt = select(func.count(User.id)).where(User.department_id == department_id)
    elif department_name:
        stmt = select(func.count(User.id)).where(User.department_name == department_name)
    else:
        return 0
    result = await db.execute(stmt)
    return int(result.scalar() or 0)

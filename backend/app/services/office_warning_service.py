from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_warning_record import OfficeWarningRecord
from app.models.user import User
from app.models.user_role import UserRole
from app.services.message_service import create_system_message
from app.services.office_stats_service import get_department_monthly_stats, normalize_stat_month
from app.services.role_service import get_role_by_code


WARNING_TYPE_DEPT_MONTH_AVG = "dept_month_avg_exceeded"


async def office_message_receiver_user_ids(db: AsyncSession) -> list[int]:
    """与人均部门预警、低库存逻辑一致：office_admin + system_admin；若无则全员。"""
    ids: set[int] = set()
    for code in ("office_admin", "system_admin"):
        role = await get_role_by_code(db, code)
        if role is None:
            continue
        result = await db.execute(select(UserRole.user_id).where(UserRole.role_id == role.id))
        ids.update(int(r) for r in result.scalars().all())
    if ids:
        return sorted(ids)
    all_users = await db.execute(select(User.id))
    return [int(r) for r in all_users.scalars().all()]


async def check_department_month_avg_warnings(
    db: AsyncSession,
    *,
    stat_month: str | None = None,
    threshold_amount: float = 30.0,
) -> list[OfficeWarningRecord]:
    month = normalize_stat_month(stat_month)
    stats = await get_department_monthly_stats(db, stat_month=month, threshold_amount=threshold_amount)
    receiver_user_ids = await office_message_receiver_user_ids(db)

    created_or_existing: list[OfficeWarningRecord] = []

    for stat in stats:
        if not stat.exceeded:
            continue

        stmt = select(OfficeWarningRecord).where(
            OfficeWarningRecord.department_id == stat.department_id,
            OfficeWarningRecord.stat_month == stat.stat_month,
            OfficeWarningRecord.warning_type == WARNING_TYPE_DEPT_MONTH_AVG,
        )
        result = await db.execute(stmt)
        warning = result.scalar_one_or_none()
        if warning is None:
            warning = OfficeWarningRecord(
                department_id=stat.department_id,
                department_name=stat.department_name,
                stat_month=stat.stat_month,
                warning_type=WARNING_TYPE_DEPT_MONTH_AVG,
                total_amount=stat.total_amount,
                user_count=stat.user_count,
                avg_amount=stat.avg_amount,
                threshold_amount=stat.threshold_amount,
            )
            db.add(warning)
            await db.commit()
            await db.refresh(warning)

        created_or_existing.append(warning)

        for receiver_user_id in receiver_user_ids:
            await create_system_message(
                db,
                receiver_user_id=receiver_user_id,
                title="办公用品费用预警",
                content=(
                    f"{warning.stat_month} {warning.department_name or warning.department_id} "
                    f"人均领用费用 {warning.avg_amount:.2f} 元，超过阈值 {warning.threshold_amount:.2f} 元。"
                ),
                message_type="office_warning",
                related_type="office_warning_record",
                related_id=warning.id,
                warning_record_id=warning.id,
            )

    return created_or_existing

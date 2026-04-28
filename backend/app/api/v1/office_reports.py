from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.office_debug import DevDeptMonthlyDisplayResetIn
from app.schemas.office_inventory import OfficeCurrentStockOut
from app.schemas.office_warning import DepartmentMonthlyStatOut, OfficeWarningCheckRequest, OfficeWarningRecordOut
from app.services.office_inventory_service import list_current_stock, sync_low_stock_messages
from app.services.office_stat_offset_service import reset_department_monthly_display_to_zero
from app.services.office_stats_service import get_department_monthly_stats, get_my_department_user_count, get_my_monthly_amount
from app.services.office_warning_service import check_department_month_avg_warnings


router = APIRouter(prefix="/office-reports", tags=["Office Reports"])


def _allow_dev_office_debug() -> bool:
    s = get_settings()
    env = (s.environment or "").strip().lower()
    if env in ("development", "dev", "local"):
        return True
    return bool(s.dev_office_debug_enabled)


@router.post("/sync-messages", response_model=ApiResponse[dict])
@router.post("/sync-low-stock-messages", response_model=ApiResponse[dict], include_in_schema=False)
async def post_sync_office_messages(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[dict]:
    """同步办公用品相关系统消息：低库存预警 + 当月部门人均费用超标预警（与统计页阈值一致）。"""
    low_count, orphan_cleared = await sync_low_stock_messages(db)
    dept_warnings = await check_department_month_avg_warnings(
        db, stat_month=None, threshold_amount=30.0
    )
    return ApiResponse(
        success=True,
        message="ok",
        data={
            "low_stock_item_count": low_count,
            "orphan_messages_cleared": orphan_cleared,
            "dept_warning_count": len(dept_warnings),
        },
    )


@router.get("/current-stock", response_model=ApiResponse[list[OfficeCurrentStockOut]])
async def get_current_stock(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[OfficeCurrentStockOut]]:
    return ApiResponse(success=True, message="ok", data=await list_current_stock(db))


@router.get("/dept-monthly-stats", response_model=ApiResponse[list[DepartmentMonthlyStatOut]])
async def get_dept_monthly_stats(
    stat_month: str | None = Query(default=None, description="格式 YYYY-MM"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[DepartmentMonthlyStatOut]]:
    data = await get_department_monthly_stats(db, stat_month=stat_month)
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/my-monthly-amount", response_model=ApiResponse[dict])
async def get_my_monthly_amount_api(
    stat_month: str | None = Query(default=None, description="格式 YYYY-MM"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[dict]:
    amount = await get_my_monthly_amount(db, user_id=current_user.id, stat_month=stat_month)
    return ApiResponse(success=True, message="ok", data={"my_amount": amount})


@router.get("/my-department-user-count", response_model=ApiResponse[dict])
async def get_my_department_user_count_api(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[dict]:
    count = await get_my_department_user_count(
        db,
        department_id=current_user.department_id,
        department_name=current_user.department_name,
    )
    return ApiResponse(success=True, message="ok", data={"user_count": count})


@router.post("/dev-reset-dept-monthly-display", response_model=ApiResponse[dict])
async def post_dev_reset_dept_monthly_display(
    payload: DevDeptMonthlyDisplayResetIn,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[dict]:
    """
    开发联调：指定部门，将该部门所有人员在统计月内的「展示用」已领用金额归零基准对齐到当前原始数据，
    不删除领用记录；之后新领用/批量出库在归零后的展示值上继续累加。
    同时清除该部门该月的人均超标预警记录及关联系统消息。
    """
    if not _allow_dev_office_debug():
        raise HTTPException(
            status_code=403,
            detail="该接口仅在开发环境可用，或在 .env 设置 DEV_OFFICE_DEBUG_ENABLED=true",
        )
    try:
        data = await reset_department_monthly_display_to_zero(
            db,
            stat_month=payload.stat_month,
            department_id=payload.department_id,
            department_name=payload.department_name,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.post("/check-warnings", response_model=ApiResponse[list[OfficeWarningRecordOut]])
async def post_check_warnings(
    payload: OfficeWarningCheckRequest,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[OfficeWarningRecordOut]]:
    data = await check_department_month_avg_warnings(
        db,
        stat_month=payload.stat_month,
        threshold_amount=payload.threshold_amount,
    )
    return ApiResponse(success=True, message="ok", data=data)

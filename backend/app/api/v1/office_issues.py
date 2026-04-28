from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.office_issue import (
    IssueNotifyAddIn,
    IssueNotifyLookupOut,
    IssueNotifyRecipientOut,
    OfficeIssueBatchCreate,
    OfficeIssueCreate,
    OfficeIssueOut,
)
from app.services.office_inventory_service import (
    create_issue_batch,
    create_issue_record,
    list_issue_records,
    list_issue_records_with_filter,
)
from app.services.office_issue_notify_service import (
    add_notify_extras,
    get_user_by_ding_userid,
    list_notify_recipient_details,
    remove_notify_extra,
)


router = APIRouter(prefix="/office-issues", tags=["Office Issues"])

_issue_notify_admin = require_roles("office_admin", "system_admin")


@router.post("", response_model=ApiResponse[OfficeIssueOut])
async def create_issue(
    payload: OfficeIssueCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[OfficeIssueOut]:
    try:
        record = await create_issue_record(db, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=record)


@router.post("/batch", response_model=ApiResponse[list[OfficeIssueOut]])
async def create_issue_batch_api(
    payload: OfficeIssueBatchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[OfficeIssueOut]]:
    try:
        lines = [{"item_id": L.item_id, "quantity": L.quantity, "unit_price": L.unit_price} for L in payload.lines]
        records = await create_issue_batch(db, lines, payload.issue_date, payload.note, current_user)
        return ApiResponse(success=True, message="ok", data=records)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=ApiResponse[list[OfficeIssueOut]])
async def get_issues(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[OfficeIssueOut]]:
    return ApiResponse(success=True, message="ok", data=await list_issue_records(db))


@router.get(
    "/notify-recipients/lookup",
    response_model=ApiResponse[IssueNotifyLookupOut],
    summary="按 ding_userid 查询员工（领用钉钉通知人配置）",
)
async def lookup_issue_notify_recipient(
    ding_userid: str = Query(..., min_length=1, description="钉钉 userid"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_issue_notify_admin),
) -> ApiResponse[IssueNotifyLookupOut]:
    u = await get_user_by_ding_userid(db, ding_userid)
    if u is None:
        raise HTTPException(status_code=404, detail="未找到该钉钉用户（请确认已同步到系统）")
    return ApiResponse(
        success=True,
        message="ok",
        data=IssueNotifyLookupOut(
            ding_userid=u.ding_userid,
            name=u.name,
            department_name=u.department_name,
            position=u.position,
        ),
    )


@router.get(
    "/notify-recipients",
    response_model=ApiResponse[list[IssueNotifyRecipientOut]],
    summary="当前领用登记钉钉通知对象（环境变量 + 已追加名单）",
)
async def list_issue_notify_recipients(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_issue_notify_admin),
) -> ApiResponse[list[IssueNotifyRecipientOut]]:
    rows = await list_notify_recipient_details(db)
    return ApiResponse(
        success=True,
        message="ok",
        data=[IssueNotifyRecipientOut.model_validate(r) for r in rows],
    )


@router.post(
    "/notify-recipients",
    response_model=ApiResponse[dict],
    summary="追加领用登记钉钉通知人（须不在当前名单中）",
)
async def add_issue_notify_recipients(
    payload: IssueNotifyAddIn,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_issue_notify_admin),
) -> ApiResponse[dict]:
    try:
        n = await add_notify_extras(db, payload.ding_userids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={"added": n})


@router.delete(
    "/notify-recipients/{ding_userid}",
    response_model=ApiResponse[dict],
    summary="从追加名单中移除领用钉钉通知人（环境变量项不可由此删除）",
)
async def delete_issue_notify_recipient(
    ding_userid: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_issue_notify_admin),
) -> ApiResponse[dict]:
    try:
        await remove_notify_extra(db, ding_userid)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={"removed": ding_userid.strip()})


@router.get("/query", response_model=ApiResponse[list])
async def query_issues(
    creator_name: str | None = Query(None, description="领用人姓名（模糊）"),
    department_name: str | None = Query(None, description="领用部门（模糊）"),
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(30, ge=1, description="最多返回条数；与 all_rows 二选一语义见 all_rows"),
    all_rows: bool = Query(
        False,
        description="为 true 时不限制条数，返回全部匹配记录（不传或 false 时仍使用 limit）",
    ),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list]:
    eff_limit: int | None = None if all_rows else limit
    data = await list_issue_records_with_filter(
        db,
        creator_name=creator_name,
        department_name=department_name,
        start_date=start_date,
        end_date=end_date,
        limit=eff_limit,
    )
    return ApiResponse(success=True, message="ok", data=data)

from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.uniform_batch_excel_import_record import UniformBatchExcelImportRecord
from app.models.uniform_inbound_excel_import_record import UniformInboundExcelImportRecord
from app.models.user import User
from app.utils.china_time import isoformat_cn_naive, now_cn_naive
from app.schemas.common import ApiResponse
from app.schemas.office_issue import IssueNotifyAddIn, IssueNotifyLookupOut, IssueNotifyRecipientOut
from app.schemas.uniform import (
    UniformBatchOutboundCreate,
    UniformBatchOutboundOut,
    UniformInboundBatchOut,
    UniformInboundCreate,
    UniformInboundLineOut,
    UniformIssueBatchCreate,
    UniformIssueCreate,
    UniformIssueOut,
    UniformStockRow,
)
from app.services.uniform_excel_service import (
    build_uniform_batch_template_bytes,
    build_uniform_inbound_template_bytes,
    commit_uniform_batch_outbound_from_preview,
    commit_uniform_inbound_from_preview,
    export_uniform_stock_excel_bytes,
    get_uniform_batch_excel_import_backup_path,
    get_uniform_inbound_excel_import_backup_path,
    list_uniform_batch_excel_import_records,
    list_uniform_inbound_excel_import_records,
    preview_uniform_batch_outbound_excel_with_stock,
    preview_uniform_inbound_excel,
)
from app.services.uniform_issue_notify_service import (
    add_notify_extras as uniform_add_issue_notify_extras,
    get_user_by_ding_userid as uniform_get_user_by_ding_userid,
    list_notify_recipient_details as uniform_list_issue_notify_recipient_details,
    remove_notify_extra as uniform_remove_issue_notify_extra,
)
from app.services.uniform_service import (
    create_uniform_batch_outbound,
    create_uniform_inbound,
    create_uniform_issue,
    create_uniform_issues_batch,
    list_uniform_batch_outbounds,
    list_uniform_inbound_batches,
    list_uniform_issues_query,
    list_uniform_stock,
)

router = APIRouter(prefix="/uniform", tags=["Uniform / 工衣"])

_office_admin = require_roles("office_admin", "system_admin")


@router.get("/ping", response_model=ApiResponse[dict], summary="工衣模块探活（无需登录，OpenAPI 可搜 uniform）")
async def uniform_ping() -> ApiResponse[dict]:
    return ApiResponse(success=True, message="ok", data={"module": "uniform", "ok": True})


@router.get("/stock", response_model=ApiResponse[list[UniformStockRow]])
async def get_uniform_stock(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[UniformStockRow]]:
    """任意登录用户可读，供领用/出库页校验库存；入库等写操作仍仅行政管理员。"""
    data = await list_uniform_stock(db)
    return ApiResponse(success=True, message="ok", data=data)


@router.post("/inbound", response_model=ApiResponse[list[UniformInboundLineOut]])
async def post_uniform_inbound(
    payload: UniformInboundCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_office_admin),
) -> ApiResponse[list[UniformInboundLineOut]]:
    try:
        data = await create_uniform_inbound(db, payload, created_by_user_id=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/inbound/template-excel")
async def download_uniform_inbound_template(_: User = Depends(_office_admin)):
    raw = build_uniform_inbound_template_bytes()
    return StreamingResponse(
        BytesIO(raw),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=uniform_inbound_template.xlsx"},
    )


@router.post("/inbound/import-excel-preview", response_model=ApiResponse[dict])
async def uniform_inbound_import_preview(
    file: UploadFile = File(...),
    _: User = Depends(_office_admin),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(success=False, message="仅支持 .xlsx", data=None)
    content = await file.read()
    data = preview_uniform_inbound_excel(content)
    if not data.get("valid"):
        return ApiResponse(success=False, message=data.get("message", "校验失败"), data=data)
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/inbound/batches", response_model=ApiResponse[list[UniformInboundBatchOut]])
async def get_uniform_inbound_batches(
    creator_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[list[UniformInboundBatchOut]]:
    data = await list_uniform_inbound_batches(
        db, creator_name=creator_name, start_date=start_date, end_date=end_date, limit=limit
    )
    return ApiResponse(success=True, message="ok", data=data)


class UniformInboundImportCommitBody(BaseModel):
    lines: list[dict] = Field(min_length=1)


@router.post("/inbound/import-excel-commit", response_model=ApiResponse[dict])
async def uniform_inbound_import_commit(
    body: UniformInboundImportCommitBody,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_office_admin),
):
    try:
        result = await commit_uniform_inbound_from_preview(
            db,
            body.lines,
            created_by_user_id=current_user.id,
            inbound_datetime=now_cn_naive(),
            current_user=current_user,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result.get("success"):
        return ApiResponse(success=False, message=result.get("message", "失败"), data=result)
    return ApiResponse(success=True, message=result.get("message", "ok"), data=result)


@router.post("/issues", response_model=ApiResponse[UniformIssueOut])
async def post_uniform_issue(
    payload: UniformIssueCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[UniformIssueOut]:
    try:
        data = await create_uniform_issue(db, payload, current_user=current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.post("/issues/batch", response_model=ApiResponse[list[UniformIssueOut]])
async def post_uniform_issues_batch(
    payload: UniformIssueBatchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[UniformIssueOut]]:
    try:
        data = await create_uniform_issues_batch(db, payload, current_user=current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/issues/query", response_model=ApiResponse[list[UniformIssueOut]])
async def query_uniform_issues(
    receiver_name: str | None = Query(None),
    department_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1),
    all_rows: bool = Query(
        False,
        description="为 true 时不限制条数，返回全部匹配记录（不传或 false 时仍使用 limit）",
    ),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[UniformIssueOut]]:
    eff_limit: int | None = None if all_rows else limit
    data = await list_uniform_issues_query(
        db,
        receiver_name=receiver_name,
        department_name=department_name,
        start_date=start_date,
        end_date=end_date,
        limit=eff_limit,
    )
    return ApiResponse(success=True, message="ok", data=data)


@router.get(
    "/issue-notify-recipients/lookup",
    response_model=ApiResponse[IssueNotifyLookupOut],
    summary="工衣领用：按 ding_userid 查询员工（钉钉通知人配置）",
)
async def uniform_issue_notify_lookup(
    ding_userid: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[IssueNotifyLookupOut]:
    u = await uniform_get_user_by_ding_userid(db, ding_userid)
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
    "/issue-notify-recipients",
    response_model=ApiResponse[list[IssueNotifyRecipientOut]],
    summary="工衣领用：当前钉钉通知对象（环境变量 + 已追加）",
)
async def uniform_issue_notify_list(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[list[IssueNotifyRecipientOut]]:
    rows = await uniform_list_issue_notify_recipient_details(db)
    return ApiResponse(
        success=True,
        message="ok",
        data=[IssueNotifyRecipientOut.model_validate(r) for r in rows],
    )


@router.post(
    "/issue-notify-recipients",
    response_model=ApiResponse[dict],
    summary="工衣领用：追加钉钉通知人",
)
async def uniform_issue_notify_add(
    payload: IssueNotifyAddIn,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[dict]:
    try:
        n = await uniform_add_issue_notify_extras(db, payload.ding_userids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={"added": n})


@router.delete(
    "/issue-notify-recipients/{ding_userid}",
    response_model=ApiResponse[dict],
    summary="工衣领用：从追加名单移除钉钉通知人",
)
async def uniform_issue_notify_delete(
    ding_userid: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[dict]:
    try:
        await uniform_remove_issue_notify_extra(db, ding_userid)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={})


@router.post("/batch-outbounds", response_model=ApiResponse[UniformBatchOutboundOut])
async def post_uniform_batch_outbound(
    payload: UniformBatchOutboundCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_office_admin),
) -> ApiResponse[UniformBatchOutboundOut]:
    try:
        data = await create_uniform_batch_outbound(db, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/batch-outbounds", response_model=ApiResponse[list[UniformBatchOutboundOut]])
async def get_uniform_batch_outbounds(
    creator_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
) -> ApiResponse[list[UniformBatchOutboundOut]]:
    data = await list_uniform_batch_outbounds(
        db, creator_name=creator_name, start_date=start_date, end_date=end_date, limit=limit
    )
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/batch-outbounds/template-excel")
async def download_uniform_batch_template(_: User = Depends(_office_admin)):
    raw = build_uniform_batch_template_bytes()
    return StreamingResponse(
        BytesIO(raw),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=uniform_batch_outbound_template.xlsx"},
    )


@router.get("/batch-outbounds/export-stock-excel")
async def export_uniform_stock_excel(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """与 GET /stock 相同：任意登录用户可导出当前可见口径的库存总表。"""
    raw = await export_uniform_stock_excel_bytes(db)
    return StreamingResponse(
        BytesIO(raw),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=uniform_stock_summary.xlsx"},
    )


@router.post("/batch-outbounds/import-excel-preview", response_model=ApiResponse[dict])
async def uniform_batch_import_preview(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(success=False, message="仅支持 .xlsx", data=None)
    content = await file.read()
    data = await preview_uniform_batch_outbound_excel_with_stock(db, content)
    if not data.get("valid"):
        return ApiResponse(success=False, message=data.get("message", "校验失败"), data=data)
    return ApiResponse(success=True, message="ok", data=data)


class UniformBatchImportCommitBody(BaseModel):
    lines: list[dict] = Field(min_length=1)
    outbound_date: datetime


@router.post("/batch-outbounds/import-excel-commit", response_model=ApiResponse[dict])
async def uniform_batch_import_commit(
    body: UniformBatchImportCommitBody,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_office_admin),
):
    try:
        result = await commit_uniform_batch_outbound_from_preview(db, body.lines, body.outbound_date, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if not result.get("success"):
        return ApiResponse(success=False, message=result.get("message", "失败"), data=result)
    return ApiResponse(success=True, message=result.get("message", "ok"), data=result)


@router.get("/batch-outbounds/excel-import-records", response_model=ApiResponse[list])
async def get_uniform_batch_excel_import_records(
    admin_name: str | None = Query(None, description="操作人姓名（模糊）"),
    detail_keyword: str | None = Query(None, description="明细关键词（模糊），匹配摘要中的规格描述"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
):
    records = await list_uniform_batch_excel_import_records(
        db,
        admin_name=admin_name,
        detail_keyword=detail_keyword,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
    data = [
        {
            "id": r.id,
            "created_by_name": r.created_by_name,
            "created_at": isoformat_cn_naive(r.created_at),
            "total_rows": r.total_rows,
            "success_count": r.success_count,
            "fail_count": r.fail_count,
            "items_summary": r.items_summary,
        }
        for r in records
    ]
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/batch-outbounds/excel-import-records/{record_id}/excel")
async def download_uniform_batch_excel_import_backup(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
):
    stmt = select(UniformBatchExcelImportRecord).where(UniformBatchExcelImportRecord.id == record_id)
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    path = get_uniform_batch_excel_import_backup_path(rec)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"uniform_batch_excel_import_backup_{record_id}.xlsx",
    )


@router.get("/inbound/excel-import-records", response_model=ApiResponse[list])
async def get_uniform_inbound_excel_import_records(
    admin_name: str | None = Query(None, description="操作人姓名（模糊）"),
    detail_keyword: str | None = Query(None, description="明细关键词（模糊），匹配摘要中的规格描述"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
):
    records = await list_uniform_inbound_excel_import_records(
        db,
        admin_name=admin_name,
        detail_keyword=detail_keyword,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
    data = [
        {
            "id": r.id,
            "created_by_name": r.created_by_name,
            "created_at": isoformat_cn_naive(r.created_at),
            "total_rows": r.total_rows,
            "success_count": r.success_count,
            "fail_count": r.fail_count,
            "items_summary": r.items_summary,
        }
        for r in records
    ]
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/inbound/excel-import-records/{record_id}/excel")
async def download_uniform_inbound_excel_import_backup(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_office_admin),
):
    stmt = select(UniformInboundExcelImportRecord).where(UniformInboundExcelImportRecord.id == record_id)
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    path = get_uniform_inbound_excel_import_backup_path(rec)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"uniform_inbound_excel_import_backup_{record_id}.xlsx",
    )

from datetime import datetime
from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.office_batch_outbound_import_record import OfficeBatchOutboundImportRecord
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.office_batch_outbound import BatchOutboundCreate, BatchOutboundOut
from app.services.office_batch_outbound_import_service import (
    OUTBOUND_EXCEL_HEADERS,
    commit_batch_outbound_from_preview,
    get_batch_outbound_import_backup_path,
    list_batch_outbound_import_records,
    preview_batch_outbound_from_excel,
)
from app.services.office_batch_outbound_service import create_batch_outbound, get_batch_outbound_by_id, list_batch_outbounds
from app.services.office_purchase_import_service import export_stock_to_excel
from app.utils.china_time import isoformat_cn_naive, now_cn_naive


router = APIRouter(prefix="/office-batch-outbounds", tags=["Office Batch Outbounds"])


@router.post("", response_model=ApiResponse[BatchOutboundOut])
async def post_batch_outbound(
    payload: BatchOutboundCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[BatchOutboundOut]:
    try:
        batch = await create_batch_outbound(db, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    data = await get_batch_outbound_by_id(db, batch.id)
    if not data:
        raise HTTPException(status_code=500, detail="创建成功但返回数据失败")
    return ApiResponse(success=True, message="ok", data=data)


@router.get("", response_model=ApiResponse[list[BatchOutboundOut]])
async def get_batch_outbounds(
    creator_name: str | None = Query(None, description="出库人姓名（模糊）"),
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(30, ge=1, le=500, description="最多返回条数"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[BatchOutboundOut]]:
    data = await list_batch_outbounds(db, creator_name=creator_name, start_date=start_date, end_date=end_date, limit=limit)
    return ApiResponse(success=True, message="ok", data=data)


class BatchOutboundImportCommitLine(BaseModel):
    item_id: int
    item_name: str
    model: str = "/"
    unit: str = ""
    quantity: float
    unit_price: float
    note: str | None = None


class BatchOutboundImportCommitPayload(BaseModel):
    lines: list[BatchOutboundImportCommitLine]


@router.get("/template-excel")
async def download_batch_outbound_template(_: User = Depends(get_current_user)):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(OUTBOUND_EXCEL_HEADERS)
        ws.append(["A4纸", 10])
    buf = BytesIO()
    wb.save(buf)
    return StreamingResponse(
        BytesIO(buf.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=batch_outbound_import_template.xlsx"},
    )


@router.post("/import-excel-preview")
async def batch_outbound_import_preview(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(success=False, message="仅支持 .xlsx 格式", data=None)
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        return ApiResponse(success=False, message="文件不超过 5MB", data=None)
    result = await preview_batch_outbound_from_excel(db, content)
    return ApiResponse(
        success=result.get("valid", False),
        message=result.get("message", ""),
        data={"lines": result.get("lines", []), "missing": result.get("missing", [])},
    )


@router.post("/import-excel-commit")
async def batch_outbound_import_commit(
    payload: BatchOutboundImportCommitPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.lines:
        return ApiResponse(success=False, message="无有效数据", data=None)
    lines = [
        {
            "item_id": ln.item_id,
            "item_name": ln.item_name,
            "model": ln.model,
            "unit": ln.unit,
            "quantity": ln.quantity,
            "unit_price": ln.unit_price,
            "note": ln.note,
        }
        for ln in payload.lines
    ]
    result = await commit_batch_outbound_from_preview(db, lines, now_cn_naive(), current_user)
    return ApiResponse(success=result["success"], message=result["message"], data=result.get("data"))


@router.get("/export-stock-excel")
async def export_stock_excel_batch_outbound(db: AsyncSession = Depends(get_db), _: User = Depends(get_current_user)):
    data = await export_stock_to_excel(db)
    return StreamingResponse(
        BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=stock_summary.xlsx"},
    )


@router.get("/import-records", response_model=ApiResponse[list])
async def get_batch_outbound_import_records(
    admin_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    records = await list_batch_outbound_import_records(
        db, admin_name=admin_name, start_date=start_date, end_date=end_date, limit=limit
    )
    data = [
        {
            "id": r.id,
            "created_by_name": r.created_by_name,
            "created_at": isoformat_cn_naive(r.created_at),
            "total_rows": r.total_rows,
            "success_count": r.success_count,
            "fail_count": r.fail_count,
        }
        for r in records
    ]
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/import-records/{record_id}/excel")
async def download_batch_outbound_import_backup(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(OfficeBatchOutboundImportRecord).where(OfficeBatchOutboundImportRecord.id == record_id)
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    path = get_batch_outbound_import_backup_path(rec)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"batch_outbound_import_backup_{record_id}.xlsx",
    )

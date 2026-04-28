from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.office_purchase_import_record import OfficePurchaseImportRecord
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.office_purchase import OfficePurchaseBatchCreate, OfficePurchaseCreate, OfficePurchaseOut
from app.services.office_inventory_service import (
    create_purchase_batch,
    create_purchase_record,
    list_purchase_records,
    list_purchase_records_with_filter,
)
from app.services.office_purchase_import_service import (
    PURCHASE_EXCEL_HEADERS,
    commit_purchases_from_preview,
    export_stock_to_excel,
    get_purchase_backup_file_path,
    list_purchase_import_records,
    preview_purchases_from_excel,
)
from app.utils.china_time import isoformat_cn_naive, now_cn_naive


router = APIRouter(prefix="/office-purchases", tags=["Office Purchases"])


@router.post("", response_model=ApiResponse[OfficePurchaseOut])
async def create_purchase(
    payload: OfficePurchaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[OfficePurchaseOut]:
    record = await create_purchase_record(db, payload, current_user.id)
    return ApiResponse(success=True, message="ok", data=record)


@router.post("/batch", response_model=ApiResponse[list[OfficePurchaseOut]])
async def create_purchase_batch_api(
    payload: OfficePurchaseBatchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[OfficePurchaseOut]]:
    try:
        lines = [{"item_id": L.item_id, "quantity": L.quantity, "unit_price": L.unit_price} for L in payload.lines]
        records = await create_purchase_batch(
            db, lines, payload.purchase_date, payload.note, current_user.id
        )
        return ApiResponse(success=True, message="ok", data=records)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("", response_model=ApiResponse[list[OfficePurchaseOut]])
async def get_purchases(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[OfficePurchaseOut]]:
    return ApiResponse(success=True, message="ok", data=await list_purchase_records(db))


@router.get("/query", response_model=ApiResponse[list])
async def query_purchases(
    creator_name: str | None = Query(None, description="采购人姓名（模糊）"),
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(30, ge=1, le=500, description="最多返回条数"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list]:
    data = await list_purchase_records_with_filter(
        db, creator_name=creator_name, start_date=start_date, end_date=end_date, limit=limit
    )
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/import-template-excel")
async def download_purchase_import_template(_: User = Depends(get_current_user)):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(PURCHASE_EXCEL_HEADERS)
        ws.append(["A4纸", 10])
    buf = BytesIO()
    wb.save(buf)
    return StreamingResponse(
        BytesIO(buf.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=office_purchase_import_template.xlsx"},
    )


@router.post("/import-excel-preview")
async def purchase_import_excel_preview(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(success=False, message="仅支持 .xlsx 格式，请使用 Excel 另存为 .xlsx 后上传", data=None)
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        return ApiResponse(success=False, message="文件不超过 5MB", data=None)
    result = await preview_purchases_from_excel(db, content)
    return ApiResponse(
        success=result.get("valid", False),
        message=result.get("message", ""),
        data={"lines": result.get("lines", []), "missing": result.get("missing", [])},
    )


class PurchaseImportCommitLine(BaseModel):
    item_id: int
    item_name: str
    model: str = "/"
    unit: str = ""
    quantity: float
    unit_price: float
    note: str | None = None


class PurchaseImportCommitPayload(BaseModel):
    lines: list[PurchaseImportCommitLine]


@router.post("/import-excel-commit")
async def purchase_import_excel_commit(
    payload: PurchaseImportCommitPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not payload.lines:
        return ApiResponse(success=False, message="无有效数据", data=None)
    lines = [ln.model_dump() for ln in payload.lines]
    try:
        result = await commit_purchases_from_preview(db, lines, now_cn_naive(), current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=result["success"], message=result["message"], data=result.get("data"))


@router.get("/export-stock-excel")
async def export_stock_excel(_: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    data = await export_stock_to_excel(db)
    return StreamingResponse(
        BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=office_stock_inventory.xlsx"},
    )


@router.get("/import-records", response_model=ApiResponse[list])
async def get_purchase_import_records(
    admin_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500, description="最多返回条数"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    records = await list_purchase_import_records(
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
async def download_purchase_import_backup(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(OfficePurchaseImportRecord).where(OfficePurchaseImportRecord.id == record_id)
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    path = get_purchase_backup_file_path(rec)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"purchase_import_backup_{record_id}.xlsx",
    )

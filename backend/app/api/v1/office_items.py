from io import BytesIO

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.office_item_import_record import OfficeItemImportRecord
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.office_item import OfficeItemCreate, OfficeItemOut, OfficeItemUpdate
from app.services.office_inventory_service import (
    create_office_item,
    delete_office_item,
    list_item_create_records_with_filter,
    list_office_items,
    update_office_item,
)
from app.services.office_item_import_service import (
    EXCEL_HEADERS,
    commit_items_import_from_preview,
    export_items_to_excel,
    get_backup_file_path,
    list_import_records,
    preview_items_import_from_excel,
)


router = APIRouter(prefix="/office-items", tags=["Office Items"])


@router.post("", response_model=ApiResponse[OfficeItemOut])
async def create_item(
    payload: OfficeItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[OfficeItemOut]:
    try:
        item = await create_office_item(
            db,
            payload,
            created_by_user_id=current_user.id,
            created_by_name=current_user.name,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=item)


@router.get("", response_model=ApiResponse[list[OfficeItemOut]])
async def get_items(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[OfficeItemOut]]:
    return ApiResponse(success=True, message="ok", data=await list_office_items(db))


@router.put("/{item_id}", response_model=ApiResponse[OfficeItemOut])
async def put_item(
    item_id: int,
    payload: OfficeItemUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[OfficeItemOut]:
    item = await update_office_item(db, item_id, payload)
    if item is None:
        raise HTTPException(status_code=404, detail="Office item not found")
    return ApiResponse(success=True, message="ok", data=item)


@router.delete("/{item_id}", response_model=ApiResponse[None])
async def delete_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[None]:
    deleted = await delete_office_item(db, item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Office item not found")
    return ApiResponse(success=True, message="ok", data=None)


@router.get("/template-excel")
async def download_template(_: User = Depends(get_current_user)):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(EXCEL_HEADERS)
        ws.append(["A4纸", "包", "70g", 25.0, 25.0, 50, "示例行"])
    buf = BytesIO()
    wb.save(buf)
    return StreamingResponse(
        BytesIO(buf.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=office_items_template.xlsx"},
    )


class ItemImportCommitLine(BaseModel):
    name: str
    unit: str
    model: str = "/"
    price: float = 0.0
    accounting_price: float = 0.0
    safety_stock: float = 0.0
    note: str | None = None
    enabled: bool = True


class ItemImportCommitPayload(BaseModel):
    lines: list[ItemImportCommitLine]


@router.post("/import-excel-preview")
async def import_excel_preview(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        return ApiResponse(success=False, message="仅支持 .xlsx 格式，请使用 Excel 另存为 .xlsx 后上传", data=None)
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        return ApiResponse(success=False, message="文件不超过 5MB", data=None)
    result = await preview_items_import_from_excel(db, content)
    return ApiResponse(
        success=result.get("valid", False),
        message=result.get("message", ""),
        data={"lines": result.get("lines", []), "duplicates": result.get("duplicates", [])},
    )


@router.post("/import-excel-commit")
async def import_excel_commit(
    payload: ItemImportCommitPayload,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    lines = [ln.model_dump() for ln in payload.lines]
    result = await commit_items_import_from_preview(db, lines, current_user)
    return ApiResponse(success=result["success"], message=result["message"], data=result.get("data"))


@router.get("/export-excel")
async def export_excel(db: AsyncSession = Depends(get_db), _: User = Depends(get_current_user)):
    data = await export_items_to_excel(db)
    return StreamingResponse(
        BytesIO(data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=office_items.xlsx"},
    )


@router.get("/create-records", response_model=ApiResponse[list])
async def get_create_records(
    creator_name: str | None = Query(None, description="新增人姓名（模糊）"),
    start_date: str | None = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str | None = Query(None, description="结束日期 YYYY-MM-DD"),
    limit: int = Query(30, ge=1, le=500, description="最多返回条数"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list]:
    data = await list_item_create_records_with_filter(
        db, creator_name=creator_name, start_date=start_date, end_date=end_date, limit=limit
    )
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/import-records", response_model=ApiResponse[list])
async def get_import_records(
    admin_name: str | None = Query(None),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    limit: int = Query(30, ge=1, le=500, description="最多返回条数"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    records = await list_import_records(
        db, admin_name=admin_name, start_date=start_date, end_date=end_date, limit=limit
    )
    data = [
        {
            "id": r.id,
            "created_by_name": r.created_by_name,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "total_rows": r.total_rows,
            "success_count": r.success_count,
            "fail_count": r.fail_count,
        }
        for r in records
    ]
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/import-records/{record_id}/excel")
async def download_import_backup(
    record_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
):
    stmt = select(OfficeItemImportRecord).where(OfficeItemImportRecord.id == record_id)
    rec = (await db.execute(stmt)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="记录不存在")
    path = get_backup_file_path(rec)
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="备份文件不存在")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"import_backup_{record_id}.xlsx",
    )

"""批量出库 Excel 导入：预览、确认、备份与导入记录。"""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_batch_outbound_import_record import OfficeBatchOutboundImportRecord
from app.models.user import User
from app.schemas.office_batch_outbound import BatchOutboundCreate, BatchOutboundLineCreate
from app.services.office_batch_outbound_service import create_batch_outbound
from app.services.office_inventory_service import list_current_stock
from app.services.office_purchase_import_service import preview_purchases_from_excel
from app.utils.china_time import beijing_day_end_exclusive_naive, beijing_day_start_naive, now_cn_naive

OUTBOUND_EXCEL_HEADERS = ["物品名称", "数量"]


def _get_backup_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    backup_dir = backend_dir / "uploads" / "office_batch_outbound_imports"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


async def preview_batch_outbound_from_excel(
    db: AsyncSession,
    file_bytes: bytes,
) -> dict[str, Any]:
    """
    解析 Excel，校验物品在库且库存充足。
    表头两列：物品名称、数量。型号与单价以物品库为准（与采购 Excel 导入规则一致）。
    """
    base = await preview_purchases_from_excel(db, file_bytes)
    if not base.get("valid"):
        missing = base.get("missing") or []
        if missing:
            return {
                "valid": False,
                "message": f"{'、'.join(sorted(missing))} 不在库中，请添加新物品再批量出库",
                "lines": [],
                "missing": list(sorted(missing)),
            }
        return base

    lines: list[dict[str, Any]] = base.get("lines") or []
    stock_list = await list_current_stock(db)
    running: dict[int, float] = {s.item_id: float(s.current_stock) for s in stock_list}

    for ln in lines:
        item_id = int(ln["item_id"])
        qty = float(ln["quantity"])
        avail = running.get(item_id, 0.0)
        if qty > avail:
            name = ln.get("item_name", "?")
            return {
                "valid": False,
                "message": f"物品「{name}」出库数量超过库存，当前仅剩 {avail}",
                "lines": [],
                "missing": [],
            }
        running[item_id] = avail - qty

    return {
        "valid": True,
        "message": "校验通过，请确认后提交",
        "lines": lines,
        "missing": [],
    }


async def commit_batch_outbound_from_preview(
    db: AsyncSession,
    lines: list[dict[str, Any]],
    outbound_date: datetime,
    current_user: User,
) -> dict[str, Any]:
    """根据预览结果创建批量出库（扣减库存）。"""
    if not lines:
        return {"success": False, "message": "无有效数据", "data": None}

    payload = BatchOutboundCreate(
        lines=[BatchOutboundLineCreate(item_id=int(ln["item_id"]), quantity=float(ln["quantity"])) for ln in lines],
        outbound_date=outbound_date,
        note=None,
    )
    batch = await create_batch_outbound(db, payload, current_user)

    ts = now_cn_naive().strftime("%Y%m%d%H%M%S")
    backup_name = f"batch_outbound_import_{ts}.xlsx"
    backup_dir = _get_backup_dir()
    backup_path = backup_dir / backup_name
    relative_path = f"uploads/office_batch_outbound_imports/{backup_name}"

    wb = Workbook()
    ws = wb.active or wb.create_sheet("批量出库导入")
    ws.append(["物品名称", "型号", "数量", "出库单价", "出库时间", "备注"])
    for ln in lines:
        ws.append([
            ln.get("item_name", ""),
            ln.get("model", "/"),
            ln.get("quantity", 0),
            ln.get("unit_price", 0),
            outbound_date.strftime("%Y-%m-%d %H:%M:%S"),
            ln.get("note") or "",
        ])
    wb.save(backup_path)

    record = OfficeBatchOutboundImportRecord(
        created_by_user_id=current_user.id,
        created_by_name=current_user.name,
        created_at=now_cn_naive(),
        backup_file_path=relative_path,
        total_rows=len(lines) + 1,
        success_count=len(lines),
        fail_count=0,
        error_summary=None,
    )
    db.add(record)
    await db.commit()

    return {
        "success": True,
        "message": f"成功出库 {len(lines)} 条明细",
        "data": {"total": len(lines), "success_count": len(lines), "batch_id": batch.id, "import_record_id": record.id},
    }


async def list_batch_outbound_import_records(
    db: AsyncSession,
    *,
    admin_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[OfficeBatchOutboundImportRecord]:
    from sqlalchemy import select

    limit = min(max(limit, 1), 500)
    stmt = select(OfficeBatchOutboundImportRecord)
    if admin_name and admin_name.strip():
        stmt = stmt.where(OfficeBatchOutboundImportRecord.created_by_name.ilike(f"%{admin_name.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(OfficeBatchOutboundImportRecord.created_at >= beijing_day_start_naive(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            stmt = stmt.where(OfficeBatchOutboundImportRecord.created_at < beijing_day_end_exclusive_naive(end_date))
        except ValueError:
            pass
    stmt = stmt.order_by(OfficeBatchOutboundImportRecord.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


def get_batch_outbound_import_backup_path(record: OfficeBatchOutboundImportRecord) -> Path | None:
    if not record or not record.backup_file_path:
        return None
    backend_dir = Path(__file__).resolve().parents[2]
    p = backend_dir / record.backup_file_path
    return p if p.is_file() else None

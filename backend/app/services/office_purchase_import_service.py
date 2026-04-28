"""采购 Excel 批量导入、库存导出、备份。"""
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import load_workbook, Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_item import OfficeItem
from app.models.office_purchase_import_record import OfficePurchaseImportRecord
from app.models.office_purchase_record import OfficePurchaseRecord
from app.models.user import User
from app.utils.china_time import beijing_day_end_exclusive_naive, beijing_day_start_naive

PURCHASE_EXCEL_HEADERS = ["物品名称", "数量"]
STOCK_EXCEL_HEADERS = ["物品名称", "单位", "型号", "采购单价", "核算单价", "安全库存", "库存数量", "备注"]


def _get_backup_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    backup_dir = backend_dir / "uploads" / "office_purchase_imports"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def _validate_row_simple(row: list[str], row_idx: int) -> tuple[bool, str]:
    """新模板：物品名称、数量。"""
    if len(row) < 2:
        return False, f"第{row_idx}行列数不足（需至少：物品名称、数量）"
    if not (row[0] or "").strip():
        return False, f"第{row_idx}行物品名称不能为空"
    try:
        qty = float(row[1] if len(row) > 1 else 0 or 0)
        if qty <= 0:
            return False, f"第{row_idx}行数量必须大于0"
    except (ValueError, TypeError):
        return False, f"第{row_idx}行数量需为数字"
    return True, ""


def _parse_row_simple(row: list[Any]) -> dict[str, Any]:
    """模板必填：物品名称、数量。若 Excel 含型号/备注列（如与批量出库共用表头）仍可读入；单价与展示型号以物品库为准。"""
    return {
        "name": (row[0] or "").strip(),
        "model": (row[2] if len(row) > 2 else "") or None,
        "quantity": float(row[1] or 0),
        "note": (row[3] if len(row) > 3 else "") or None,
    }


async def preview_purchases_from_excel(
    db: AsyncSession,
    file_bytes: bytes,
) -> dict[str, Any]:
    """
    预览采购 Excel：解析并校验所有物品是否在库。
    返回 {valid: bool, lines: [...], missing: [...]}。
    若 valid=True，lines 含 item_id, item_name, model, unit, quantity, unit_price；
    若 valid=False，missing 含不在库中的物品名称列表。
    """
    try:
        wb = load_workbook(filename=BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as e:
        err_msg = str(e).strip()
        if "does not support" in err_msg.lower() or "openpyxl" in err_msg.lower():
            return {"valid": False, "message": "仅支持 .xlsx 格式", "lines": [], "missing": []}
        return {"valid": False, "message": f"Excel 格式错误：{err_msg[:100]}", "lines": [], "missing": []}

    ws = wb.active
    if not ws:
        return {"valid": False, "message": "Excel 无有效工作表", "lines": [], "missing": []}

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {"valid": False, "message": "Excel 无数据", "lines": [], "missing": []}

    header_row = [str(c or "").strip() for c in rows[0]]
    expected = PURCHASE_EXCEL_HEADERS[:2]
    if header_row[:2] != expected:
        return {
            "valid": False,
            "message": f"表头前2列需为：{', '.join(expected)}",
            "lines": [],
            "missing": [],
        }

    stmt = select(OfficeItem.id, OfficeItem.name, OfficeItem.model, OfficeItem.unit, OfficeItem.price)
    result = await db.execute(stmt)
    items_raw = result.all()
    by_name: dict[str, list[tuple[int, str, str, str, float]]] = {}
    by_name_model: dict[tuple[str, str], tuple[int, str, str, str, float]] = {}
    for r in items_raw:
        item_id, name, model, unit, price = r[0], (r[1] or "").strip(), (r[2] or "").strip() or "/", (r[3] or ""), float(r[4] or 0)
        t = (item_id, name, model, unit, price)
        by_name_model[(name, model)] = t
        by_name.setdefault(name, []).append(t)

    lines: list[dict[str, Any]] = []
    missing: set[str] = set()

    for i, row in enumerate(rows[1:], start=2):
        row_list = [str(c) if c is not None else "" for c in (row or [])]
        ok, err = _validate_row_simple(row_list, i)
        if not ok:
            return {"valid": False, "message": err, "lines": [], "missing": []}

        parsed = _parse_row_simple(row_list)
        name, model_opt, quantity, note = parsed["name"], parsed["model"], parsed["quantity"], parsed["note"]

        item_t = None
        model_val = (str(model_opt).strip() or "") if model_opt is not None else ""
        if model_val:
            item_t = by_name_model.get((name, model_val))
        if item_t is None:
            candidates = by_name.get(name, [])
            if len(candidates) == 0:
                missing.add(name)
                continue
            if len(candidates) > 1:
                return {
                    "valid": False,
                    "message": f"第{i}行物品「{name}」在库中对应多种型号，无法仅凭名称匹配，请在物品库中保证该名称唯一或区分名称后再导入",
                    "lines": [],
                    "missing": [],
                }
            item_t = candidates[0]

        item_id, item_name, model, unit, unit_price = item_t
        lines.append({
            "item_id": item_id,
            "item_name": item_name,
            "model": model,
            "unit": unit,
            "quantity": quantity,
            "unit_price": unit_price,
            "note": note,
        })

    if missing:
        return {
            "valid": False,
            "message": f"{'、'.join(sorted(missing))}不在库中，请添加新物品再采购入库",
            "lines": [],
            "missing": list(sorted(missing)),
        }

    return {
        "valid": True,
        "message": "校验通过，请确认后提交",
        "lines": lines,
        "missing": [],
    }


async def commit_purchases_from_preview(
    db: AsyncSession,
    lines: list[dict[str, Any]],
    purchase_date: datetime,
    current_user: User,
) -> dict[str, Any]:
    """根据预览结果提交采购入库，在原库基础上累加。purchase_date 为北京时间（无时区）。"""
    from app.services.office_inventory_service import create_purchase_batch
    from app.utils.china_time import now_cn_naive

    line_dicts = [
        {"item_id": ln["item_id"], "quantity": ln["quantity"], "unit_price": ln["unit_price"], "note": ln.get("note")}
        for ln in lines
    ]
    records = await create_purchase_batch(db, line_dicts, purchase_date, None, current_user.id)

    ts = now_cn_naive().strftime("%Y%m%d%H%M%S")
    backup_name = f"purchase_import_{ts}.xlsx"
    backup_dir = _get_backup_dir()
    backup_path = backup_dir / backup_name
    relative_path = f"uploads/office_purchase_imports/{backup_name}"

    wb = Workbook()
    ws = wb.active or wb.create_sheet("采购导入")
    ws.append(["物品名称", "型号", "数量", "采购单价", "采购日期", "备注"])
    for ln in lines:
        ws.append([
            ln.get("item_name", ""),
            ln.get("model", "/"),
            ln.get("quantity", 0),
            ln.get("unit_price", 0),
            purchase_date.strftime("%Y-%m-%d %H:%M:%S"),
            ln.get("note") or "",
        ])
    wb.save(backup_path)

    record = OfficePurchaseImportRecord(
        created_by_user_id=current_user.id,
        created_by_name=current_user.name,
        created_at=now_cn_naive(),
        backup_file_path=relative_path,
        total_rows=len(lines) + 1,
        success_count=len(records),
        fail_count=0,
        error_summary=None,
    )
    db.add(record)
    await db.commit()

    return {
        "success": True,
        "message": f"成功导入 {len(records)} 条采购",
        "data": {"total": len(lines), "success_count": len(records), "import_record_id": record.id},
    }


async def export_stock_to_excel(db: AsyncSession) -> bytes:
    from app.services.office_inventory_service import list_current_stock, list_office_items

    stock_list = await list_current_stock(db)
    items = await list_office_items(db)
    item_map = {i.id: i for i in items}

    wb = Workbook()
    ws = wb.active or wb.create_sheet("库存总表")
    ws.title = "库存总表"
    ws.append(STOCK_EXCEL_HEADERS)
    for s in stock_list:
        item = item_map.get(s.item_id)
        price = item.price if item else 0
        accounting_price = item.accounting_price if item else 0
        safety_stock = s.safety_stock
        ws.append([
            s.item_name,
            s.unit,
            s.model or "/",
            price,
            accounting_price,
            safety_stock,
            s.current_stock,
            (item.note or "") if item else "",
        ])

    from io import BytesIO
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def list_purchase_import_records(
    db: AsyncSession,
    *,
    admin_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[OfficePurchaseImportRecord]:
    limit = min(max(limit, 1), 500)
    stmt = (
        select(OfficePurchaseImportRecord)
        .order_by(OfficePurchaseImportRecord.created_at.desc())
        .limit(limit)
    )
    if admin_name and admin_name.strip():
        stmt = stmt.where(OfficePurchaseImportRecord.created_by_name.ilike(f"%{admin_name.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(OfficePurchaseImportRecord.created_at >= beijing_day_start_naive(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            stmt = stmt.where(OfficePurchaseImportRecord.created_at < beijing_day_end_exclusive_naive(end_date))
        except ValueError:
            pass
    result = await db.execute(stmt)
    return list(result.scalars().all())


def get_purchase_backup_file_path(record: OfficePurchaseImportRecord) -> Path | None:
    if not record or not record.backup_file_path:
        return None
    backend_dir = Path(__file__).resolve().parents[2]
    p = backend_dir / record.backup_file_path
    return p if p.is_file() else None

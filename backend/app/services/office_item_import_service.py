"""办公用品 Excel 导入、导出、备份。"""
import json
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_item import OfficeItem
from app.models.office_item_create_record import OfficeItemCreateRecord
from app.models.office_item_import_record import OfficeItemImportRecord
from app.utils.china_time import now_cn_naive
from app.models.user import User

EXCEL_HEADERS = ["物品名称", "单位", "型号", "采购单价", "核算单价", "安全库存", "备注"]


def _get_backup_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    backup_dir = backend_dir / "uploads" / "office_item_imports"
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


def _validate_row(row: list[str], row_idx: int) -> tuple[bool, str]:
    if len(row) < len(EXCEL_HEADERS):
        return False, f"第{row_idx}行列数不足"
    if not (row[0] or "").strip():
        return False, f"第{row_idx}行物品名称不能为空"
    if not (row[1] or "").strip():
        return False, f"第{row_idx}行单位不能为空"
    try:
        for i in (3, 4, 5):
            v = float(row[i] if i < len(row) else 0 or 0)
            if v < 0:
                return False, f"第{row_idx}行数值不能为负"
    except (ValueError, TypeError):
        return False, f"第{row_idx}行采购单价/核算单价/安全库存需为数字"
    return True, ""


def _parse_row(row: list[Any]) -> dict[str, Any]:
    return {
        "name": (row[0] or "").strip(),
        "unit": (row[1] or "").strip() or "个",
        "model": (row[2] or "").strip() or "/",
        "price": float(row[3] or 0),
        "accounting_price": float(row[4] or 0),
        "safety_stock": float(row[5] or 0),
        "note": (row[6] or "").strip() or None,
        "enabled": True,
    }


def _item_key(name: str, model: str | None) -> tuple[str, str]:
    n = (name or "").strip()
    m = (model or "").strip() or "/"
    return (n, m)


def _dup_display(name: str, model: str | None) -> str:
    m = (model or "").strip() or "/"
    return f"{name}（{m if m != '/' else '通用'}）"


def _load_excel_rows(file_bytes: bytes) -> tuple[list[list[str]] | None, str | None]:
    try:
        wb = load_workbook(filename=BytesIO(file_bytes), read_only=True, data_only=True)
    except Exception as e:
        err_msg = str(e).strip()
        if "does not support" in err_msg.lower() or "openpyxl" in err_msg.lower():
            return None, "仅支持 .xlsx 格式，请用 Excel 另存为 .xlsx 后重新上传"
        return None, f"Excel 格式错误：{err_msg[:100]}"

    ws = wb.active
    if not ws:
        return None, "Excel 无有效工作表"

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return None, "Excel 无数据"

    str_rows: list[list[str]] = []
    for ri, row in enumerate(rows):
        if ri == 0:
            str_rows.append([str(c or "").strip() for c in (row or [])])
        else:
            str_rows.append([str(c) if c is not None else "" for c in (row or [])])

    if str_rows[0] != EXCEL_HEADERS:
        return None, f"表头需为：{', '.join(EXCEL_HEADERS)}"

    return str_rows, None


async def preview_items_import_from_excel(db: AsyncSession, file_bytes: bytes) -> dict[str, Any]:
    """
    解析 Excel，校验格式；若与物品库或表内（名称+型号）重复则 valid=False。
    无重复则返回 lines 供前端确认后提交。
    """
    str_rows, err = _load_excel_rows(file_bytes)
    if err:
        return {"valid": False, "message": err, "lines": [], "duplicates": []}

    data_rows = str_rows[1:]

    stmt = select(OfficeItem.name, OfficeItem.model)
    result = await db.execute(stmt)
    existing_keys = {_item_key(r[0] or "", r[1]) for r in result.all()}

    lines: list[dict[str, Any]] = []
    duplicate_labels: list[str] = []
    seen_in_file: set[tuple[str, str]] = set()

    for i, row_list in enumerate(data_rows, start=2):
        ok, verr = _validate_row(row_list, i)
        if not ok:
            return {"valid": False, "message": verr, "lines": [], "duplicates": []}

        parsed = _parse_row(row_list)
        key = _item_key(parsed["name"], parsed["model"])

        if key in existing_keys or key in seen_in_file:
            duplicate_labels.append(_dup_display(parsed["name"], parsed["model"]))
            continue

        seen_in_file.add(key)
        lines.append(
            {
                "name": parsed["name"],
                "unit": parsed["unit"],
                "model": parsed["model"],
                "price": parsed["price"],
                "accounting_price": parsed["accounting_price"],
                "safety_stock": parsed["safety_stock"],
                "note": parsed["note"],
                "enabled": True,
            }
        )

    if duplicate_labels:
        uniq = sorted(set(duplicate_labels))
        return {
            "valid": False,
            "message": f"{'、'.join(uniq)}为重复物品，请重新确认再批量增加新物品",
            "lines": [],
            "duplicates": uniq,
        }

    if not lines:
        return {"valid": False, "message": "未解析到可新增的物品行", "lines": [], "duplicates": []}

    return {"valid": True, "message": "校验通过，请确认后提交", "lines": lines, "duplicates": []}


async def commit_items_import_from_preview(
    db: AsyncSession,
    lines: list[dict[str, Any]],
    current_user: User,
) -> dict[str, Any]:
    """确认后批量新增物品（单事务），并写备份与导入记录。"""
    if not lines:
        return {"success": False, "message": "无有效数据", "data": None}

    stmt = select(OfficeItem.name, OfficeItem.model)
    result = await db.execute(stmt)
    existing_keys = {_item_key(r[0] or "", r[1]) for r in result.all()}
    pending: set[tuple[str, str]] = set()

    for ln in lines:
        key = _item_key(ln.get("name", ""), ln.get("model"))
        if key in existing_keys or key in pending:
            return {
                "success": False,
                "message": f"{_dup_display(key[0], key[1])}为重复物品，请重新确认再批量增加新物品",
                "data": None,
            }
        pending.add(key)

    success_count = 0
    for ln in lines:
        item = OfficeItem(
            name=(ln.get("name") or "").strip(),
            unit=(ln.get("unit") or "").strip() or "个",
            model=(ln.get("model") or "").strip() or "/",
            price=float(ln.get("price") or 0),
            accounting_price=float(ln.get("accounting_price") or 0),
            safety_stock=float(ln.get("safety_stock") or 0),
            note=(ln.get("note") or "").strip() or None,
            enabled=bool(ln.get("enabled", True)),
        )
        db.add(item)
        await db.flush()
        db.add(
            OfficeItemCreateRecord(
                item_id=item.id,
                created_by_user_id=current_user.id,
                created_by_name=current_user.name,
                item_name=item.name,
                unit=item.unit,
                model=item.model or "/",
                price=item.price,
                accounting_price=item.accounting_price,
                safety_stock=item.safety_stock,
                note=item.note,
            )
        )
        success_count += 1

    ts = now_cn_naive().strftime("%Y%m%d%H%M%S")
    backup_name = f"import_backup_{ts}.xlsx"
    backup_path = _get_backup_dir() / backup_name
    relative_path = f"uploads/office_item_imports/{backup_name}"

    wb = Workbook()
    ws = wb.active or wb.create_sheet("物品导入")
    ws.append(EXCEL_HEADERS)
    for ln in lines:
        ws.append([
            ln.get("name", ""),
            ln.get("unit", ""),
            ln.get("model", "/"),
            ln.get("price", 0),
            ln.get("accounting_price", 0),
            ln.get("safety_stock", 0),
            ln.get("note") or "",
        ])
    wb.save(backup_path)

    record = OfficeItemImportRecord(
        created_by_user_id=current_user.id,
        created_by_name=current_user.name,
        created_at=now_cn_naive(),
        backup_file_path=relative_path,
        total_rows=len(lines) + 1,
        success_count=success_count,
        fail_count=0,
        duplicate_names=json.dumps([]),
        error_summary=None,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return {
        "success": True,
        "message": f"成功导入 {success_count} 条物品",
        "data": {"total": len(lines), "success_count": success_count, "import_record_id": record.id},
    }


async def export_items_to_excel(db: AsyncSession) -> bytes:
    stmt = select(OfficeItem).order_by(OfficeItem.id.asc())
    result = await db.execute(stmt)
    items = list(result.scalars().all())

    wb = Workbook()
    ws = wb.active or wb.create_sheet("物品总表")
    ws.title = "物品总表"
    ws.append(EXCEL_HEADERS)
    for item in items:
        ws.append([
            item.name,
            item.unit,
            item.model or "/",
            item.price,
            item.accounting_price,
            item.safety_stock,
            item.note or "",
        ])

    from io import BytesIO
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def list_import_records(
    db: AsyncSession,
    *,
    admin_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[OfficeItemImportRecord]:
    limit = min(max(limit, 1), 500)
    stmt = (
        select(OfficeItemImportRecord)
        .order_by(OfficeItemImportRecord.created_at.desc())
        .limit(limit)
    )
    if admin_name and admin_name.strip():
        stmt = stmt.where(OfficeItemImportRecord.created_by_name.ilike(f"%{admin_name.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(OfficeItemImportRecord.created_at >= datetime.strptime(start_date[:10], "%Y-%m-%d"))
        except ValueError:
            pass
    if end_date:
        try:
            from datetime import timedelta
            end_dt = datetime.strptime(end_date[:10], "%Y-%m-%d") + timedelta(days=1)
            stmt = stmt.where(OfficeItemImportRecord.created_at < end_dt)
        except ValueError:
            pass
    result = await db.execute(stmt)
    return list(result.scalars().all())


def get_backup_file_path(record: OfficeItemImportRecord) -> Path | None:
    if not record or not record.backup_file_path:
        return None
    backend_dir = Path(__file__).resolve().parents[2]
    p = backend_dir / record.backup_file_path
    return p if p.is_file() else None

"""工衣 Excel：入库、批量出库预览与提交。"""
from __future__ import annotations

import logging
import re
import unicodedata
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.uniform_batch_excel_import_record import UniformBatchExcelImportRecord
from app.models.uniform_inbound_excel_import_record import UniformInboundExcelImportRecord
from app.models.user import User
from app.utils.china_time import beijing_day_end_exclusive_naive, beijing_day_start_naive, now_cn_naive, to_cn_naive
from app.schemas.uniform import UniformBatchLineCreate, UniformBatchOutboundCreate, UniformInboundCreate, UniformInboundLineCreate
from app.services.uniform_service import (
    _aggregate_stock,
    _gender_label,
    _style_label,
    assert_batch_outbound_lines_fit_stock,
    create_uniform_batch_outbound,
    create_uniform_inbound,
    list_uniform_stock,
    normalize_uniform_dims,
)

logger = logging.getLogger(__name__)

# 入库 Excel 与批量出库模板列一致（不含日期列；入库时间以提交时系统时间为准）
UNIFORM_INBOUND_HEADERS = ["性别", "码数", "规格", "数量"]
UNIFORM_BATCH_HEADERS = ["性别", "码数", "规格", "数量"]

_RE_BATCH_GENDER = re.compile(r"^(男|女|male|female|m|f|nan|nv)$", re.IGNORECASE)
_RE_BATCH_STYLE = re.compile(r"^(短袖|长袖|short|long|duanxiu|changxiu)$", re.IGNORECASE)

# Excel 中常见的「隐形」字符：零宽、BOM 等，混入后易导致肉眼以为合规但实际不匹配模板
_ZW_AND_BOM = frozenset("\ufeff\u200b\u200c\u200d\u2060")


def _normalize_excel_cell_text(raw: Any, *, for_number: bool = False) -> str:
    """去除 BOM/不间断空格/零宽字符后 strip；数字列另做 NFKC（全角数字等）。"""
    if raw is None:
        return ""
    s = str(raw).replace("\ufeff", "").replace("\u00a0", " ")
    s = "".join(ch for ch in s if ch not in _ZW_AND_BOM)
    s = s.strip()
    if for_number:
        s = unicodedata.normalize("NFKC", s)
    return s.strip()


def _normalize_excel_header_token(raw: Any) -> str:
    s = _normalize_excel_cell_text(raw)
    return unicodedata.normalize("NFKC", s)


def _excel_cell_is_effectively_empty(val: Any) -> bool:
    return _normalize_excel_cell_text(val) == ""


def _assert_header_row_only_four_columns(header: tuple[Any, ...], *, row_label: str) -> None:
    if len(header) <= 4:
        return
    for j in range(4, len(header)):
        v = header[j]
        if v is None or _excel_cell_is_effectively_empty(v):
            continue
        show = _normalize_excel_cell_text(v)[:40]
        raise ValueError(
            f"{row_label}仅允许四列（与下载模板一致），第{j + 1}列存在内容「{show}」，请删除多余列或清空。"
        )


def _assert_batch_row_only_four_columns(row: tuple[Any, ...], row_no: int) -> None:
    if len(row) <= 4:
        return
    for j in range(4, len(row)):
        v = row[j]
        if v is None or _excel_cell_is_effectively_empty(v):
            continue
        show = _normalize_excel_cell_text(v)[:40]
        raise ValueError(
            f"表格须与模板一致，仅四列（性别、码数、规格、数量）。"
            f"第{row_no}行第{j + 1}列存在内容「{show}」，请删除多余列或清空后重试。"
        )


def _strict_excel_batch_gender(raw: Any) -> str:
    s = _normalize_excel_cell_text(raw)
    if not s:
        raise ValueError("性别为空")
    if not _RE_BATCH_GENDER.fullmatch(s):
        raise ValueError(
            f"性别须与模板一致（男/女，或 male/female 等规范写法），"
            f"不能含其它符号或说明文字（当前：{s[:24]}）。"
        )
    return s


def _strict_excel_batch_style(raw: Any) -> str:
    s = _normalize_excel_cell_text(raw)
    if not s:
        raise ValueError("规格为空")
    if not _RE_BATCH_STYLE.fullmatch(s):
        raise ValueError(
            f"规格须与模板一致（短袖/长袖，或 short/long），"
            f"不能含其它符号或说明文字（当前：{s[:24]}）。"
        )
    return s


def _strict_excel_batch_int(val: Any, label: str, *, ge: int = 1) -> int:
    if isinstance(val, bool):
        raise ValueError(f"{label}格式不正确")
    if val is None:
        raise ValueError(f"{label}为空")
    if isinstance(val, (int, float)):
        if isinstance(val, float) and not val.is_integer():
            raise ValueError(f"{label}须为整数，不能为小数")
        n = int(val)
    else:
        s = _normalize_excel_cell_text(val, for_number=True)
        if not s:
            raise ValueError(f"{label}为空")
        if not re.fullmatch(r"-?\d+", s):
            raise ValueError(
                f"{label}须为不含小数、单位的纯整数，不能夹杂其它字符（当前：{s[:24]}）。"
            )
        n = int(s)
    if n < ge:
        raise ValueError(f"{label}须≥{ge}")
    return n


def _strict_int_for_inbound_commit(val: Any, label: str, row_hint: str) -> int:
    if isinstance(val, bool):
        raise ValueError(f"数据与模板不一致，已取消本次入库：{label}格式不正确{row_hint}。")
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if not val.is_integer():
            raise ValueError(f"数据与模板不一致，已取消本次入库：{label}须为整数，不能为小数{row_hint}。")
        return int(val)
    raise ValueError(f"数据与模板不一致，已取消本次入库：{label}须为整数{row_hint}。")


def validate_uniform_inbound_excel_commit_lines(lines: list[dict[str, Any]]) -> None:
    """提交入库前再次校验（防止绕过预览篡改请求体）；不通过则抛 ValueError，不入库。"""
    if not lines:
        raise ValueError("无有效明细，已取消本次入库。")
    for ln in lines:
        row_no = ln.get("row")
        row_hint = f"（对应 Excel 第 {row_no} 行）" if isinstance(row_no, int) else ""
        g, st = ln.get("gender"), ln.get("style")
        if g not in ("male", "female"):
            raise ValueError(
                f"数据与模板不一致，已取消本次入库：性别须为规范值（男/女等）{row_hint}，"
                f"请勿夹杂说明、标点或其它符号。"
            )
        if st not in ("short", "long"):
            raise ValueError(
                f"数据与模板不一致，已取消本次入库：规格须为规范值（短袖/长袖等）{row_hint}，"
                f"请勿夹杂其它字符。"
            )
        try:
            sz_raw = ln["size"]
            qty_raw = ln["quantity"]
        except KeyError:
            raise ValueError(f"数据与模板不一致，已取消本次入库：缺少码数或数量{row_hint}。") from None
        sz = _strict_int_for_inbound_commit(sz_raw, "码数", row_hint)
        qty = _strict_int_for_inbound_commit(qty_raw, "数量", row_hint)
        if qty < 1:
            raise ValueError(f"数据与模板不一致，已取消本次入库：数量须≥1{row_hint}。")
        try:
            normalize_uniform_dims(str(g), sz, str(st))
        except ValueError as e:
            raise ValueError(f"数据与模板不一致，已取消本次入库：{e}{row_hint}") from e


def preview_uniform_inbound_excel(file_bytes: bytes) -> dict[str, Any]:
    wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    if not ws:
        return {"valid": False, "message": "Excel 校验未通过，已取消本次入库：空表格。", "lines": []}
    rows_iter = ws.iter_rows(values_only=True)
    header = next(rows_iter, None)
    header_tup = tuple(header) if header else ()
    try:
        _assert_header_row_only_four_columns(header_tup, row_label="表头")
    except ValueError as e:
        return {"valid": False, "message": f"Excel 校验未通过，已取消本次入库：{e}", "lines": []}
    if (
        len(header_tup) < 4
        or [_normalize_excel_header_token(header_tup[i]) for i in range(4)] != UNIFORM_INBOUND_HEADERS
    ):
        return {
            "valid": False,
            "message": f"Excel 校验未通过，已取消本次入库：表头须与模板完全一致：{'、'.join(UNIFORM_INBOUND_HEADERS)}，"
            f"勿增删列或混入其它字符。",
            "lines": [],
        }

    def _row_first_four_empty_inbound(tup: tuple[Any, ...]) -> bool:
        cells = [tup[i] if i < len(tup) else None for i in range(4)]
        return all(v is None or _excel_cell_is_effectively_empty(v) for v in cells)

    lines_out: list[dict[str, Any]] = []
    row_no = 1
    for row in rows_iter:
        row_no += 1
        if not row:
            continue
        tup = tuple(row)
        try:
            _assert_batch_row_only_four_columns(tup, row_no)
        except ValueError as e:
            return {"valid": False, "message": f"Excel 校验未通过，已取消本次入库：第{row_no}行 {e}", "lines": []}
        if _row_first_four_empty_inbound(tup):
            continue
        try:
            gender = _strict_excel_batch_gender(tup[0])
            size = _strict_excel_batch_int(tup[1], "码数", ge=1)
            style = _strict_excel_batch_style(tup[2])
            qty = _strict_excel_batch_int(tup[3], "数量", ge=1)
            g, sz, st = normalize_uniform_dims(gender, size, style)
            lines_out.append({"gender": g, "size": sz, "style": st, "quantity": qty, "row": row_no})
        except ValueError as e:
            return {"valid": False, "message": f"Excel 校验未通过，已取消本次入库：第{row_no}行 {e}", "lines": []}
        except Exception as e:
            return {"valid": False, "message": f"Excel 校验未通过，已取消本次入库：第{row_no}行 {e}", "lines": []}

    if not lines_out:
        return {"valid": False, "message": "Excel 校验未通过，已取消本次入库：未解析到有效数据行。", "lines": []}
    return {"valid": True, "message": f"共 {len(lines_out)} 行，请确认后提交", "lines": lines_out}


def _uniform_inbound_excel_import_backup_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    d = backend_dir / "uploads" / "uniform_inbound_excel_imports"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def commit_uniform_inbound_from_preview(
    db: AsyncSession,
    lines: list[dict[str, Any]],
    *,
    created_by_user_id: int | None,
    inbound_datetime: datetime,
    current_user: User,
) -> dict[str, Any]:
    if not lines:
        return {"success": False, "message": "无数据"}
    validate_uniform_inbound_excel_commit_lines(lines)
    payload_lines = [
        UniformInboundLineCreate(
            gender=str(ln["gender"]),
            size=int(ln["size"]),
            style=str(ln["style"]),
            quantity=int(ln["quantity"]),
        )
        for ln in lines
    ]
    await create_uniform_inbound(
        db,
        UniformInboundCreate(inbound_date=inbound_datetime, lines=payload_lines),
        created_by_user_id=created_by_user_id,
    )

    try:
        ts = now_cn_naive().strftime("%Y%m%d%H%M%S")
        backup_name = f"uniform_inbound_excel_import_{ts}.xlsx"
        backup_dir = _uniform_inbound_excel_import_backup_dir()
        backup_path = backup_dir / backup_name
        relative_path = f"uploads/uniform_inbound_excel_imports/{backup_name}"
        idt = to_cn_naive(inbound_datetime)
        idt_str = idt.strftime("%Y-%m-%d %H:%M:%S")
        wb = Workbook()
        ws = wb.active or wb.create_sheet("入库")
        ws.append([*UNIFORM_INBOUND_HEADERS, "入库时间"])
        for ln in lines:
            ws.append(
                [
                    _uniform_excel_display_gender(str(ln["gender"])),
                    int(ln["size"]),
                    _uniform_excel_display_style(str(ln["style"])),
                    int(ln["quantity"]),
                    idt_str,
                ]
            )
        wb.save(backup_path)
        items_summary = _uniform_import_items_summary(lines)
        rec = UniformInboundExcelImportRecord(
            created_by_user_id=current_user.id,
            created_by_name=current_user.name,
            created_at=now_cn_naive(),
            backup_file_path=relative_path,
            total_rows=len(lines) + 1,
            success_count=len(lines),
            fail_count=0,
            error_summary=None,
            items_summary=items_summary,
        )
        db.add(rec)
        await db.commit()
    except Exception as exc:
        logger.warning("uniform inbound excel import backup/record failed (inbound already committed): %s", exc)
        await db.rollback()

    return {"success": True, "message": f"已入库 {len(payload_lines)} 条明细", "count": len(payload_lines)}


def preview_uniform_batch_outbound_excel(file_bytes: bytes) -> dict[str, Any]:
    wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    if not ws:
        return {"valid": False, "message": "空表格", "lines": []}
    rows_iter = ws.iter_rows(values_only=True)
    header = next(rows_iter, None)
    header_tup = tuple(header) if header else ()
    try:
        _assert_header_row_only_four_columns(header_tup, row_label="表头")
    except ValueError as e:
        return {"valid": False, "message": f"Excel 校验未通过，已取消解析：{e}", "lines": []}
    if (
        len(header_tup) < 4
        or [_normalize_excel_header_token(header_tup[i]) for i in range(4)] != UNIFORM_BATCH_HEADERS
    ):
        return {
            "valid": False,
            "message": f"Excel 校验未通过，已取消解析：表头须与模板完全一致：{'、'.join(UNIFORM_BATCH_HEADERS)}。",
            "lines": [],
        }
    lines_out: list[dict[str, Any]] = []
    row_no = 1

    def _row_first_four_empty(tup: tuple[Any, ...]) -> bool:
        cells = [tup[i] if i < len(tup) else None for i in range(4)]
        return all(v is None or _excel_cell_is_effectively_empty(v) for v in cells)

    for row in rows_iter:
        row_no += 1
        if not row:
            continue
        tup = tuple(row)
        try:
            _assert_batch_row_only_four_columns(tup, row_no)
        except ValueError as e:
            return {"valid": False, "message": f"Excel 校验未通过，已取消解析：第{row_no}行 {e}", "lines": []}
        if _row_first_four_empty(tup):
            continue
        try:
            gender = _strict_excel_batch_gender(tup[0])
            size = _strict_excel_batch_int(tup[1], "码数", ge=1)
            style = _strict_excel_batch_style(tup[2])
            qty = _strict_excel_batch_int(tup[3], "数量", ge=1)
            g, sz, st = normalize_uniform_dims(gender, size, style)
            lines_out.append({"gender": g, "size": sz, "style": st, "quantity": qty, "row": row_no})
        except ValueError as e:
            return {
                "valid": False,
                "message": f"Excel 校验未通过，已取消解析：第{row_no}行 {e}",
                "lines": [],
            }
        except Exception as e:
            return {"valid": False, "message": f"Excel 校验未通过，已取消解析：第{row_no}行 {e}", "lines": []}

    if not lines_out:
        return {"valid": False, "message": "未解析到有效行", "lines": []}
    return {"valid": True, "message": f"共 {len(lines_out)} 行，请确认后提交", "lines": lines_out}


async def preview_uniform_batch_outbound_excel_with_stock(db: AsyncSession, file_bytes: bytes) -> dict[str, Any]:
    """解析 + 模板合规 + 当前库存能否整单出库。"""
    data = preview_uniform_batch_outbound_excel(file_bytes)
    if not data.get("valid"):
        return data
    lines = data.get("lines") or []
    try:
        bal = await _aggregate_stock(db)
        assert_batch_outbound_lines_fit_stock(bal, lines)
    except ValueError as e:
        return {"valid": False, "message": str(e), "lines": [], "stock_ok": False}
    return {**data, "stock_ok": True}


def _uniform_batch_excel_import_backup_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[2]
    d = backend_dir / "uploads" / "uniform_batch_excel_imports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _uniform_excel_display_gender(g: str) -> str:
    return "女" if (g or "").strip().lower() == "female" else "男"


def _uniform_excel_display_style(st: str) -> str:
    return "长袖" if (st or "").strip().lower() == "long" else "短袖"


def _uniform_import_items_summary(lines: list[dict[str, Any]]) -> str | None:
    parts: list[str] = []
    for ln in lines:
        g, sz, st = str(ln["gender"]), int(ln["size"]), str(ln["style"])
        q = int(ln["quantity"])
        parts.append(f"{_gender_label(g)} {sz}码 {_style_label(st)} × {q}")
    s = "、".join(parts)
    if len(s) > 4000:
        s = s[:3999] + "…"
    return s or None


async def commit_uniform_batch_outbound_from_preview(
    db: AsyncSession,
    lines: list[dict[str, Any]],
    outbound_date: datetime,
    current_user: User,
) -> dict[str, Any]:
    if not lines:
        return {"success": False, "message": "无数据"}
    payload = UniformBatchOutboundCreate(
        outbound_date=outbound_date,
        note=None,
        lines=[
            UniformBatchLineCreate(
                gender=str(ln["gender"]),
                size=int(ln["size"]),
                style=str(ln["style"]),
                quantity=int(ln["quantity"]),
            )
            for ln in lines
        ],
    )
    await create_uniform_batch_outbound(db, payload, current_user)

    try:
        ts = now_cn_naive().strftime("%Y%m%d%H%M%S")
        backup_name = f"uniform_batch_excel_import_{ts}.xlsx"
        backup_dir = _uniform_batch_excel_import_backup_dir()
        backup_path = backup_dir / backup_name
        relative_path = f"uploads/uniform_batch_excel_imports/{backup_name}"
        od = to_cn_naive(outbound_date)
        od_str = od.strftime("%Y-%m-%d %H:%M:%S")
        wb = Workbook()
        ws = wb.active or wb.create_sheet("出库")
        ws.append([*UNIFORM_BATCH_HEADERS, "出库时间"])
        for ln in lines:
            ws.append(
                [
                    _uniform_excel_display_gender(str(ln["gender"])),
                    int(ln["size"]),
                    _uniform_excel_display_style(str(ln["style"])),
                    int(ln["quantity"]),
                    od_str,
                ]
            )
        wb.save(backup_path)
        items_summary = _uniform_import_items_summary(lines)
        rec = UniformBatchExcelImportRecord(
            created_by_user_id=current_user.id,
            created_by_name=current_user.name,
            created_at=now_cn_naive(),
            backup_file_path=relative_path,
            total_rows=len(lines) + 1,
            success_count=len(lines),
            fail_count=0,
            error_summary=None,
            items_summary=items_summary,
        )
        db.add(rec)
        await db.commit()
    except Exception as exc:
        logger.warning("uniform excel import backup/record failed (outbound already committed): %s", exc)
        await db.rollback()

    return {"success": True, "message": "批量出库已提交", "count": len(lines)}


async def list_uniform_batch_excel_import_records(
    db: AsyncSession,
    *,
    admin_name: str | None = None,
    detail_keyword: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[UniformBatchExcelImportRecord]:
    limit = min(max(limit, 1), 500)
    stmt = select(UniformBatchExcelImportRecord)
    if admin_name and admin_name.strip():
        stmt = stmt.where(UniformBatchExcelImportRecord.created_by_name.ilike(f"%{admin_name.strip()}%"))
    if detail_keyword and detail_keyword.strip():
        stmt = stmt.where(UniformBatchExcelImportRecord.items_summary.ilike(f"%{detail_keyword.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(UniformBatchExcelImportRecord.created_at >= beijing_day_start_naive(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            stmt = stmt.where(UniformBatchExcelImportRecord.created_at < beijing_day_end_exclusive_naive(end_date))
        except ValueError:
            pass
    stmt = stmt.order_by(UniformBatchExcelImportRecord.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_uniform_inbound_excel_import_records(
    db: AsyncSession,
    *,
    admin_name: str | None = None,
    detail_keyword: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[UniformInboundExcelImportRecord]:
    limit = min(max(limit, 1), 500)
    stmt = select(UniformInboundExcelImportRecord)
    if admin_name and admin_name.strip():
        stmt = stmt.where(UniformInboundExcelImportRecord.created_by_name.ilike(f"%{admin_name.strip()}%"))
    if detail_keyword and detail_keyword.strip():
        stmt = stmt.where(UniformInboundExcelImportRecord.items_summary.ilike(f"%{detail_keyword.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(UniformInboundExcelImportRecord.created_at >= beijing_day_start_naive(start_date))
        except ValueError:
            pass
    if end_date:
        try:
            stmt = stmt.where(UniformInboundExcelImportRecord.created_at < beijing_day_end_exclusive_naive(end_date))
        except ValueError:
            pass
    stmt = stmt.order_by(UniformInboundExcelImportRecord.created_at.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


def get_uniform_inbound_excel_import_backup_path(record: UniformInboundExcelImportRecord) -> Path | None:
    if not record or not record.backup_file_path:
        return None
    backend_dir = Path(__file__).resolve().parents[2]
    p = backend_dir / record.backup_file_path
    return p if p.is_file() else None


def get_uniform_batch_excel_import_backup_path(record: UniformBatchExcelImportRecord) -> Path | None:
    if not record or not record.backup_file_path:
        return None
    backend_dir = Path(__file__).resolve().parents[2]
    p = backend_dir / record.backup_file_path
    return p if p.is_file() else None


def build_uniform_inbound_template_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(UNIFORM_INBOUND_HEADERS)
        ws.append(["女", 38, "短袖", 10])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_uniform_batch_template_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(UNIFORM_BATCH_HEADERS)
        ws.append(["男", 42, "长袖", 5])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def export_uniform_stock_excel_bytes(db: AsyncSession) -> bytes:
    """当前工衣库存总表（与列表页聚合口径一致）。"""
    rows = await list_uniform_stock(db)
    wb = Workbook()
    ws = wb.active
    if ws:
        ws.append(["性别", "码数", "规格", "库存数量"])
        for r in rows:
            ws.append([r.gender_label, r.size, r.style_label, r.current_stock])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()

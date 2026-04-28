#!/usr/bin/env python3
"""
从 users.xlsx 批量插入或更新 users 表（按 ding_userid 唯一键）。

- Excel 中的 id 列仅作参考，不会写入数据库（避免主键冲突）；新用户由数据库自增 id。
- 电子工位绑定接口按 ding_userid 查 users，因此只要本脚本写入的 ding_userid 与前端输入一致即可绑定，
  无需改 seat_assignments 或其它表结构。

可选列（表头不区分大小写）：
  ding_userid（必填）, name, mobile, department_id, department_name,
  position, avatar, political_affiliation, cadre, internal_phone

用法（在 backend 目录、已配置 .env）:
  python scripts/import_users_from_excel.py --dry-run "c:\\Users\\lzp\\Desktop\\users.xlsx"
  python scripts/import_users_from_excel.py "c:\\Users\\lzp\\Desktop\\users.xlsx"
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.db.session import AsyncSessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402


def _cell_to_str(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip()
        return s or None
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v.is_integer():
            return str(int(v))
        s = str(v).strip()
        return s or None
    s = str(v).strip()
    return s or None


def _row_val(row: tuple, idx: int | None) -> str | None:
    if idx is None or idx >= len(row):
        return None
    return _cell_to_str(row[idx].value)


def load_excel_users(path: Path) -> list[dict[str, str | None]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        rows = ws.iter_rows(min_row=1, values_only=False)
        header_row = next(rows, None)
        if not header_row:
            raise ValueError("空表")
        headers: dict[str, int] = {}
        for i, cell in enumerate(header_row):
            key = _cell_to_str(cell.value)
            if key:
                headers[key.strip().lower()] = i

        def col(name: str) -> int | None:
            k = name.lower()
            return headers.get(k)

        i_ding = col("ding_userid")
        if i_ding is None:
            raise KeyError(f"缺少列 ding_userid，当前表头: {list(headers.keys())}")

        optional = (
            "name",
            "mobile",
            "department_id",
            "department_name",
            "position",
            "avatar",
            "political_affiliation",
            "cadre",
            "internal_phone",
        )
        idx_map = {n: col(n) for n in optional}

        out: list[dict[str, str | None]] = []
        for row in rows:
            if not row or all(c.value is None for c in row):
                continue
            ding = _row_val(row, i_ding)
            if not ding:
                continue
            rec: dict[str, str | None] = {"ding_userid": ding}
            for name, idx in idx_map.items():
                rec[name] = _row_val(row, idx) if idx is not None else None
            out.append(rec)
        return out
    finally:
        wb.close()


def _apply_row_to_user(u: User, rec: dict[str, str | None]) -> None:
    u.name = rec.get("name") or u.name or rec["ding_userid"]
    u.mobile = rec.get("mobile")
    u.department_id = rec.get("department_id")
    u.department_name = rec.get("department_name")
    u.position = rec.get("position")
    u.avatar = rec.get("avatar")
    u.political_affiliation = rec.get("political_affiliation")
    u.cadre = rec.get("cadre")
    u.internal_phone = rec.get("internal_phone")


async def run_import(excel_path: Path, dry_run: bool) -> None:
    records = load_excel_users(excel_path)
    print(f"[excel] 有效行数: {len(records)}")

    async with AsyncSessionLocal() as db:
        inserted = 0
        updated = 0
        for rec in records:
            ding = rec["ding_userid"]
            r = await db.execute(select(User).where(User.ding_userid == ding))
            existing = r.scalar_one_or_none()
            if existing:
                _apply_row_to_user(existing, rec)
                updated += 1
                print(f"  UPDATE ding_userid={ding} id={existing.id}")
            else:
                u = User(
                    ding_userid=ding,
                    name=rec.get("name") or ding,
                    mobile=rec.get("mobile"),
                    department_id=rec.get("department_id"),
                    department_name=rec.get("department_name"),
                    position=rec.get("position"),
                    avatar=rec.get("avatar"),
                    political_affiliation=rec.get("political_affiliation"),
                    cadre=rec.get("cadre"),
                    internal_phone=rec.get("internal_phone"),
                )
                db.add(u)
                inserted += 1
                print(f"  INSERT ding_userid={ding}")

        if dry_run:
            await db.rollback()
            print(f"[dry-run] 将插入 {inserted} 条，更新 {updated} 条（已回滚）")
        else:
            await db.commit()
            print(f"[done] 插入 {inserted} 条，更新 {updated} 条")


def main() -> None:
    p = argparse.ArgumentParser(description="从 users.xlsx 导入/更新 users（按 ding_userid）")
    p.add_argument("excel", type=Path, help="users.xlsx 路径")
    p.add_argument("--dry-run", action="store_true", help="只打印不提交")
    args = p.parse_args()
    path = args.excel.expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f"文件不存在: {path}")
    asyncio.run(run_import(path, args.dry_run))


if __name__ == "__main__":
    main()

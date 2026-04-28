#!/usr/bin/env python3
"""
根据 users.xlsx 批量更新本地 users 的人员信息字段：
- position（岗位）
- political_affiliation（政治面貌，对应 Excel 列 Political_Affiliation）
- cadre（是否干部）
- internal_phone（内线电话）

匹配键：ding_userid。

上述字段当前仅存在于 users 表；办公领用、工衣领用、采购、预警等业务表
未对这几列做历史快照，因此无需级联更新其它表。

用法（在 backend 目录）:
  python scripts/sync_users_position_from_excel.py "e:\\lzp\\研发项目\\一码通\\users.xlsx"
  python scripts/sync_users_position_from_excel.py --dry-run "path\\to\\users.xlsx"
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
        return str(v).strip() or None
    s = str(v).strip()
    return s or None


def load_excel_user_fields(path: Path) -> dict[str, dict[str, str | None]]:
    """ding_userid -> users 字段值（None 表示 Excel 为空，同步为清空）"""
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

        def col(name: str) -> int:
            k = name.lower()
            if k not in headers:
                raise KeyError(f"缺少列: {name}，当前表头: {list(headers.keys())}")
            return headers[k]

        i_ding = col("ding_userid")
        i_pos = col("position")
        i_pa = col("political_affiliation")
        i_cadre = col("cadre")
        i_phone = col("internal_phone")

        out: dict[str, dict[str, str | None]] = {}
        for row in rows:
            if not row or all(c.value is None for c in row):
                continue
            ding_cell = row[i_ding] if i_ding < len(row) else None
            ding = _cell_to_str(ding_cell.value) if ding_cell is not None else None
            if not ding:
                continue
            out[ding] = {
                "position": _cell_to_str(row[i_pos].value if i_pos < len(row) else None),
                "political_affiliation": _cell_to_str(row[i_pa].value if i_pa < len(row) else None),
                "cadre": _cell_to_str(row[i_cadre].value if i_cadre < len(row) else None),
                "internal_phone": _cell_to_str(row[i_phone].value if i_phone < len(row) else None),
            }
        return out
    finally:
        wb.close()


async def run_sync(excel_path: Path, dry_run: bool) -> None:
    excel_map = load_excel_user_fields(excel_path)
    print(f"[excel] 行数(按 ding_userid): {len(excel_map)}")

    async with AsyncSessionLocal() as db:
        r = await db.execute(select(User))
        users = r.scalars().all()

        changes = 0
        missing_in_excel = 0
        unchanged = 0

        for u in users:
            ding = (u.ding_userid or "").strip()
            if not ding or ding not in excel_map:
                if ding:
                    missing_in_excel += 1
                continue
            payload = excel_map[ding]
            same = (
                (u.position or None) == (payload["position"] or None)
                and (u.political_affiliation or None) == (payload["political_affiliation"] or None)
                and (u.cadre or None) == (payload["cadre"] or None)
                and (u.internal_phone or None) == (payload["internal_phone"] or None)
            )
            if same:
                unchanged += 1
                continue
            changes += 1
            if not dry_run:
                u.position = payload["position"]
                u.political_affiliation = payload["political_affiliation"]
                u.cadre = payload["cadre"]
                u.internal_phone = payload["internal_phone"]

        print(
            f"[users] 库内用户数: {len(users)}，Excel 未覆盖的 ding: {missing_in_excel}，"
            f"无变化: {unchanged}，将更新: {changes}"
        )

        if dry_run:
            n = 0
            for u in users:
                ding = (u.ding_userid or "").strip()
                if not ding or ding not in excel_map:
                    continue
                payload = excel_map[ding]
                same = (
                    (u.position or None) == (payload["position"] or None)
                    and (u.political_affiliation or None) == (payload["political_affiliation"] or None)
                    and (u.cadre or None) == (payload["cadre"] or None)
                    and (u.internal_phone or None) == (payload["internal_phone"] or None)
                )
                if same:
                    continue
                n += 1
                if n <= 20:
                    print(
                        "  DRY user_id={} name={!r} position {!r}->{!r} political_affiliation {!r}->{!r} cadre {!r}->{!r} internal_phone {!r}->{!r}".format(
                            u.id,
                            u.name,
                            u.position,
                            payload["position"],
                            u.political_affiliation,
                            payload["political_affiliation"],
                            u.cadre,
                            payload["cadre"],
                            u.internal_phone,
                            payload["internal_phone"],
                        )
                    )
            if n > 20:
                print(f"  ... 共 {n} 条")
            return

        await db.commit()
        print("[done] 已提交（仅 users 人员信息字段；无其它表需同步）")


def main() -> None:
    p = argparse.ArgumentParser(
        description="从 users.xlsx 同步 users.position/political_affiliation/cadre/internal_phone"
    )
    p.add_argument("excel", type=Path, help="users.xlsx 路径")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    path = args.excel.expanduser().resolve()
    if not path.is_file():
        print(f"文件不存在: {path}", file=sys.stderr)
        sys.exit(1)
    asyncio.run(run_sync(path, dry_run=args.dry_run))


if __name__ == "__main__":
    main()

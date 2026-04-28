#!/usr/bin/env python3
"""
根据钉钉导出/全量 users 表 Excel，批量更新本地 users.department_id / department_name，
并同步业务表里「按领用人快照」的部门字段（不动其它列与统计类部门主数据）。

匹配键：ding_userid（与 users.ding_userid 一致；Excel 中若为数字会转为整数字符串）。

会更新的表：
- users：department_id, department_name
- office_issue_records：receiver_user_id 命中时，receiver_department_id / receiver_department_name
- uniform_issue_records：receiver_name 与 users.name 一致且 receiver_department_name 与更新前
  users.department_name 一致（含均为空）时，更新 receiver_department_name

不会修改：office_warning_records、office_monthly_dept_stat_offset、system_messages 等按部门聚合或
与部门 ID 强绑定的汇总数据（避免误迁历史预警语义）。

用法（在 backend 目录、已配置 .env / DATABASE_URL）:
  python scripts/sync_users_department_from_excel.py "e:\\lzp\\研发项目\\一码通\\users.xlsx"
  python scripts/sync_users_department_from_excel.py --dry-run "path\\to\\users.xlsx"
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import and_, or_, select, update

# 保证可从 backend 根目录运行 scripts/xxx.py
_BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.db.session import AsyncSessionLocal  # noqa: E402
from app.models.office_issue_record import OfficeIssueRecord  # noqa: E402
from app.models.uniform_issue_record import UniformIssueRecord  # noqa: E402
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


def _norm_dept_id(v) -> str | None:
    s = _cell_to_str(v)
    return s


def _norm_dept_name(v) -> str | None:
    s = _cell_to_str(v)
    return s


def load_excel_rows(path: Path) -> dict[str, tuple[str | None, str | None]]:
    """ding_userid -> (department_id, department_name)"""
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
        i_did = col("department_id")
        i_dname = col("department_name")

        out: dict[str, tuple[str | None, str | None]] = {}
        for row in rows:
            if not row or all(c.value is None for c in row):
                continue
            ding_cell = row[i_ding] if i_ding < len(row) else None
            ding = _cell_to_str(ding_cell.value) if ding_cell is not None else None
            if not ding:
                continue
            did = _norm_dept_id(row[i_did].value) if i_did < len(row) else None
            dname = _norm_dept_name(row[i_dname].value) if i_dname < len(row) else None
            out[ding] = (did, dname)
        return out
    finally:
        wb.close()


async def run_sync(excel_path: Path, dry_run: bool) -> None:
    excel_map = load_excel_rows(excel_path)
    print(f"[excel] 行数(按 ding_userid): {len(excel_map)}")

    async with AsyncSessionLocal() as db:
        r = await db.execute(select(User))
        users = r.scalars().all()

        # (user_id, name, old_dept_id, old_dept_name, new_dept_id, new_dept_name)
        changes: list[tuple[int, str | None, str | None, str | None, str | None, str | None]] = []
        missing_in_excel = 0
        unchanged = 0

        for u in users:
            ding = (u.ding_userid or "").strip()
            if not ding or ding not in excel_map:
                if ding:
                    missing_in_excel += 1
                continue
            new_id, new_name = excel_map[ding]
            old_id, old_name = u.department_id, u.department_name
            if (old_id or None) == (new_id or None) and (old_name or None) == (new_name or None):
                unchanged += 1
                continue
            changes.append((u.id, u.name, old_id, old_name, new_id, new_name))
            if not dry_run:
                u.department_id = new_id
                u.department_name = new_name

        print(f"[users] 库内用户数: {len(users)}，Excel 未覆盖的 ding: {missing_in_excel}，无变化: {unchanged}，将更新: {len(changes)}")

        if dry_run:
            for c in changes[:20]:
                print(f"  DRY user_id={c[0]} name={c[1]!r} dept {c[2]!r}/{c[3]!r} -> {c[4]!r}/{c[5]!r}")
            if len(changes) > 20:
                print(f"  ... 共 {len(changes)} 条")
            return

        n_office = 0
        n_uniform = 0
        for uid, uname, oid, oname, nid, nname in changes:
            res = await db.execute(
                update(OfficeIssueRecord)
                .where(OfficeIssueRecord.receiver_user_id == uid)
                .values(receiver_department_id=nid, receiver_department_name=nname)
            )
            n_office += res.rowcount or 0

            if not uname:
                continue
            conds = [UniformIssueRecord.receiver_name == uname]
            if oname is None or oname == "":
                conds.append(
                    or_(
                        UniformIssueRecord.receiver_department_name.is_(None),
                        UniformIssueRecord.receiver_department_name == "",
                    )
                )
            else:
                conds.append(UniformIssueRecord.receiver_department_name == oname)
            res2 = await db.execute(
                update(UniformIssueRecord).where(and_(*conds)).values(receiver_department_name=nname)
            )
            n_uniform += res2.rowcount or 0

        await db.commit()
        print(f"[office_issue_records] 更新行数: {n_office}")
        print(f"[uniform_issue_records] 更新行数: {n_uniform}")
        print("[done] 已提交")


def main() -> None:
    p = argparse.ArgumentParser(description="从 users.xlsx 同步部门到 users 及相关领用快照表")
    p.add_argument("excel", type=Path, help="users.xlsx 路径")
    p.add_argument("--dry-run", action="store_true", help="只打印将变更的用户，不写库")
    args = p.parse_args()
    path = args.excel.expanduser().resolve()
    if not path.is_file():
        print(f"文件不存在: {path}", file=sys.stderr)
        sys.exit(1)
    asyncio.run(run_sync(path, dry_run=args.dry_run))


if __name__ == "__main__":
    main()

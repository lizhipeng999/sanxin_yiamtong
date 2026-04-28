from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.uniform_batch_outbound import UniformBatchOutbound
from app.models.uniform_batch_outbound_line import UniformBatchOutboundLine
from app.models.uniform_inbound_line import UniformInboundLine
from app.models.uniform_issue_record import UniformIssueRecord
from app.models.user import User
from app.schemas.uniform import (
    UniformBatchLineOut,
    UniformBatchOutboundCreate,
    UniformBatchOutboundOut,
    UniformInboundBatchOut,
    UniformInboundCreate,
    UniformInboundLineOut,
    UniformIssueBatchCreate,
    UniformIssueCreate,
    UniformIssueOut,
    UniformStockRow,
)
from app.services.ding_uniform_notify import (
    notify_uniform_issue_submitted,
    notify_uniform_issues_batch_submitted,
)
from app.utils.china_time import to_cn_naive

GENDER_MALE = "male"
GENDER_FEMALE = "female"
STYLE_SHORT = "short"
STYLE_LONG = "long"

# 与前端库存不足弹窗文案一致
MSG_UNIFORM_ISSUE_STOCK_SHORTAGE = "无法领取，库存不足，请联系行政人员。"
MSG_UNIFORM_OUTBOUND_STOCK_SHORTAGE = "无法出库，库存不足，请联系行政人员。"


def normalize_uniform_dims(gender: str, size: int, style: str) -> tuple[str, int, str]:
    g = (gender or "").strip().lower()
    if g in ("男", "male", "m", "nan"):
        g = GENDER_MALE
    elif g in ("女", "female", "f", "nv"):
        g = GENDER_FEMALE
    else:
        raise ValueError("性别须为男工衣(male)或女工衣(female)")

    st = (style or "").strip().lower()
    if st in ("短袖", "short", "duanxiu"):
        st = STYLE_SHORT
    elif st in ("长袖", "long", "changxiu"):
        st = STYLE_LONG
    else:
        raise ValueError("规格须为短袖(short)或长袖(long)")

    if g == GENDER_MALE:
        if not (35 <= int(size) <= 48):
            raise ValueError("男工衣码数范围为 35–48")
    else:
        if not (34 <= int(size) <= 45):
            raise ValueError("女工衣码数范围为 34–45")

    return g, int(size), st


def _gender_label(g: str) -> str:
    return "女工衣" if g == GENDER_FEMALE else "男工衣"


def _style_label(s: str) -> str:
    return "长袖" if s == STYLE_LONG else "短袖"


async def _aggregate_stock(db: AsyncSession) -> dict[tuple[str, int, str], int]:
    bal: dict[tuple[str, int, str], int] = defaultdict(int)

    r1 = await db.execute(select(UniformInboundLine))
    for row in r1.scalars().all():
        bal[(row.gender, row.size, row.style)] += int(row.quantity)

    r2 = await db.execute(select(UniformIssueRecord))
    for row in r2.scalars().all():
        bal[(row.gender, row.size, row.style)] -= int(row.quantity)

    r3 = await db.execute(
        select(UniformBatchOutboundLine.gender, UniformBatchOutboundLine.size, UniformBatchOutboundLine.style, UniformBatchOutboundLine.quantity)
    )
    for g, sz, st, qty in r3.all():
        bal[(g, sz, st)] -= int(qty)

    return bal


def assert_batch_outbound_lines_fit_stock(
    bal: dict[tuple[str, int, str], int],
    lines: list[dict[str, Any]],
) -> None:
    """按 Excel 行顺序模拟扣减；任一行超出库存则抛错（整单不落库）。lines 须含 gender/size/style/quantity，可选 row（Excel 行号）。"""
    running: dict[tuple[str, int, str], int] = dict(bal)
    for ln in lines:
        g, sz, st = str(ln["gender"]), int(ln["size"]), str(ln["style"])
        q = int(ln["quantity"])
        key = (g, sz, st)
        avail_raw = int(running.get(key, 0))
        avail = max(0, avail_raw)
        if q > avail:
            row_no = ln.get("row")
            row_hint = f"（对应 Excel 第 {row_no} 行）" if row_no else ""
            raise ValueError(
                "Excel 批量出库已取消："
                + MSG_UNIFORM_OUTBOUND_STOCK_SHORTAGE
                + f"{_gender_label(g)} {sz}码 {_style_label(st)}，当前仅剩 {avail} 件，表中本行出库数量为 {q} 件{row_hint}。"
                + "请调减数量或删除该行后重新上传。"
            )
        running[key] = avail_raw - q


async def list_uniform_stock(db: AsyncSession) -> list[UniformStockRow]:
    bal = await _aggregate_stock(db)
    rows: list[UniformStockRow] = []
    for (g, sz, st), q in sorted(bal.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])):
        rows.append(
            UniformStockRow(
                gender=g,
                size=sz,
                style=st,
                current_stock=max(0, q),
                gender_label=_gender_label(g),
                style_label=_style_label(st),
            )
        )
    return rows


async def create_uniform_inbound(
    db: AsyncSession,
    payload: UniformInboundCreate,
    *,
    created_by_user_id: int | None,
) -> list[UniformInboundLineOut]:
    dt = to_cn_naive(payload.inbound_date)
    out_lines: list[UniformInboundLine] = []
    for line in payload.lines:
        g, sz, st = normalize_uniform_dims(line.gender, line.size, line.style)
        if line.quantity < 1:
            raise ValueError("入库数量须≥1")
        row = UniformInboundLine(
            inbound_date=dt,
            gender=g,
            size=sz,
            style=st,
            quantity=int(line.quantity),
            created_by_user_id=created_by_user_id,
        )
        db.add(row)
        out_lines.append(row)
    await db.commit()
    for row in out_lines:
        await db.refresh(row)
    return [await _inbound_line_to_out(db, x) for x in out_lines]


def _uniform_inbound_batch_group_key(row: UniformInboundLine) -> tuple[int | None, datetime, int]:
    if row.created_at is None:
        return (row.created_by_user_id, row.inbound_date, 0)
    return (row.created_by_user_id, row.inbound_date, int(row.created_at.timestamp()))


async def list_uniform_inbound_batches(
    db: AsyncSession,
    *,
    creator_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[UniformInboundBatchOut]:
    limit = min(max(limit, 1), 500)
    stmt = select(UniformInboundLine)
    if creator_name and creator_name.strip():
        stmt = stmt.join(User, User.id == UniformInboundLine.created_by_user_id).where(
            User.name.ilike(f"%{creator_name.strip()}%")
        )
    if start_date:
        stmt = stmt.where(UniformInboundLine.inbound_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(UniformInboundLine.inbound_date <= datetime.fromisoformat(end_date + "T23:59:59"))

    max_fetch = 12000
    result = await db.execute(
        stmt.order_by(UniformInboundLine.created_at.desc(), UniformInboundLine.id.desc()).limit(max_fetch)
    )
    rows = list(result.scalars().all())
    if not rows:
        return []

    groups: dict[tuple[int | None, datetime, int], list[UniformInboundLine]] = defaultdict(list)
    for r in rows:
        groups[_uniform_inbound_batch_group_key(r)].append(r)

    def _group_newest_ts(g: list[UniformInboundLine]) -> float:
        ts = [x.created_at.timestamp() for x in g if x.created_at]
        return max(ts) if ts else 0.0

    sorted_keys = sorted(groups.keys(), key=lambda k: _group_newest_ts(groups[k]), reverse=True)

    take_keys = sorted_keys[:limit]
    uids = {groups[k][0].created_by_user_id for k in take_keys if groups[k][0].created_by_user_id}
    user_names: dict[int, str] = {}
    for uid in uids:
        u = await db.get(User, uid)
        if u and u.name:
            user_names[uid] = u.name

    out: list[UniformInboundBatchOut] = []
    for k in take_keys:
        grp = sorted(groups[k], key=lambda x: x.id)
        first = grp[0]
        uid = first.created_by_user_id
        cname = user_names.get(uid) if uid else None
        created_list = [x.created_at for x in grp if x.created_at]
        ca_min = min(created_list) if created_list else first.inbound_date
        out.append(
            UniformInboundBatchOut(
                id=min(x.id for x in grp),
                created_by_user_id=uid,
                created_by_name=cname,
                inbound_date=first.inbound_date,
                created_at=ca_min,
                lines=[
                    UniformBatchLineOut(gender=x.gender, size=x.size, style=x.style, quantity=x.quantity) for x in grp
                ],
            )
        )
    return out


async def _inbound_line_to_out(db: AsyncSession, row: UniformInboundLine) -> UniformInboundLineOut:
    name = None
    if row.created_by_user_id:
        u = await db.get(User, row.created_by_user_id)
        name = u.name if u else None
    return UniformInboundLineOut(
        id=row.id,
        inbound_date=row.inbound_date,
        gender=row.gender,
        size=row.size,
        style=row.style,
        quantity=row.quantity,
        created_by_user_id=row.created_by_user_id,
        created_by_name=name,
        created_at=row.created_at,
    )


async def create_uniform_issue(
    db: AsyncSession,
    payload: UniformIssueCreate,
    *,
    current_user: User,
) -> UniformIssueOut:
    g, sz, st = normalize_uniform_dims(payload.gender, payload.size, payload.style)
    qty = int(payload.quantity)
    if qty < 1:
        raise ValueError("领用数量须≥1")

    bal = await _aggregate_stock(db)
    key = (g, sz, st)
    available_raw = int(bal.get(key, 0))
    available = max(0, available_raw)
    if qty > available:
        raise ValueError(
            f"{MSG_UNIFORM_ISSUE_STOCK_SHORTAGE}"
            f"（{_gender_label(g)} {sz}码 {_style_label(st)}，当前仅剩 {available} 件）"
        )

    rec = UniformIssueRecord(
        issue_date=to_cn_naive(payload.issue_date),
        receiver_name=payload.receiver_name.strip(),
        receiver_department_name=(payload.receiver_department_name or "").strip() or None,
        gender=g,
        size=sz,
        style=st,
        quantity=qty,
        created_by_user_id=current_user.id,
        note=(payload.note or "").strip() or None,
    )
    db.add(rec)
    await db.commit()
    await db.refresh(rec)

    await notify_uniform_issue_submitted(
        db=db,
        department_name=rec.receiver_department_name,
        person_name=rec.receiver_name,
        gender=g,
        size=sz,
        style=st,
        quantity=qty,
        issue_time=rec.issue_date,
    )

    return await _issue_to_out(db, rec)


async def create_uniform_issues_batch(
    db: AsyncSession,
    payload: UniformIssueBatchCreate,
    *,
    current_user: User,
) -> list[UniformIssueOut]:
    """多条领用同一事务写入；库存按 SKU 合计校验。"""
    if not payload.lines:
        raise ValueError("至少包含一条领用明细")

    normalized: list[tuple[str, int, str, int]] = []
    need: dict[tuple[str, int, str], int] = defaultdict(int)
    for line in payload.lines:
        g, sz, st = normalize_uniform_dims(line.gender, line.size, line.style)
        q = int(line.quantity)
        if q < 1:
            raise ValueError("领用数量须≥1")
        key = (g, sz, st)
        need[key] += q
        normalized.append((g, sz, st, q))

    bal = await _aggregate_stock(db)
    for key, req in need.items():
        available_raw = int(bal.get(key, 0))
        available = max(0, available_raw)
        if req > available:
            g, sz, st = key
            raise ValueError(
                f"{MSG_UNIFORM_ISSUE_STOCK_SHORTAGE}"
                f"（{_gender_label(g)} {sz}码 {_style_label(st)}，当前仅剩 {available} 件，本次需 {req}(含待选合计)）"
            )

    issue_dt = to_cn_naive(payload.issue_date)
    receiver = payload.receiver_name.strip()
    dept = (payload.receiver_department_name or "").strip() or None
    note = (payload.note or "").strip() or None
    out_recs: list[UniformIssueRecord] = []

    for g, sz, st, q in normalized:
        rec = UniformIssueRecord(
            issue_date=issue_dt,
            receiver_name=receiver,
            receiver_department_name=dept,
            gender=g,
            size=sz,
            style=st,
            quantity=q,
            created_by_user_id=current_user.id,
            note=note,
        )
        db.add(rec)
        out_recs.append(rec)

    await db.commit()
    for rec in out_recs:
        await db.refresh(rec)

    await notify_uniform_issues_batch_submitted(
        db=db,
        department_name=dept,
        person_name=receiver,
        lines=[(g, sz, st, q) for g, sz, st, q in normalized],
        issue_time=out_recs[0].issue_date,
    )

    return [await _issue_to_out(db, r) for r in out_recs]


async def _issue_to_out(db: AsyncSession, rec: UniformIssueRecord) -> UniformIssueOut:
    creator_name = None
    if rec.created_by_user_id:
        u = await db.get(User, rec.created_by_user_id)
        creator_name = u.name if u else None
    return UniformIssueOut(
        id=rec.id,
        issue_date=rec.issue_date,
        receiver_name=rec.receiver_name,
        receiver_department_name=rec.receiver_department_name,
        gender=rec.gender,
        size=rec.size,
        style=rec.style,
        quantity=rec.quantity,
        created_by_user_id=rec.created_by_user_id,
        created_by_name=creator_name,
        note=rec.note,
        created_at=rec.created_at,
    )


async def list_uniform_issues_query(
    db: AsyncSession,
    *,
    receiver_name: str | None = None,
    department_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int | None = 30,
) -> list[UniformIssueOut]:
    stmt = select(UniformIssueRecord)
    if receiver_name and receiver_name.strip():
        stmt = stmt.where(UniformIssueRecord.receiver_name.ilike(f"%{receiver_name.strip()}%"))
    if department_name and department_name.strip():
        stmt = stmt.where(UniformIssueRecord.receiver_department_name.ilike(f"%{department_name.strip()}%"))
    if start_date:
        stmt = stmt.where(UniformIssueRecord.issue_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(UniformIssueRecord.issue_date <= datetime.fromisoformat(end_date + "T23:59:59"))
    stmt = stmt.order_by(UniformIssueRecord.issue_date.desc(), UniformIssueRecord.id.desc())
    if limit is not None:
        if limit < 1:
            raise ValueError("limit 须 >= 1")
        stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = list(result.scalars().all())
    return [await _issue_to_out(db, r) for r in rows]


async def create_uniform_batch_outbound(
    db: AsyncSession,
    payload: UniformBatchOutboundCreate,
    current_user: User,
) -> UniformBatchOutboundOut:
    if not payload.lines:
        raise ValueError("出库明细不能为空")

    bal = await _aggregate_stock(db)
    running = dict(bal)
    normalized: list[tuple[str, int, str, int]] = []
    for line in payload.lines:
        g, sz, st = normalize_uniform_dims(line.gender, line.size, line.style)
        q = int(line.quantity)
        if q < 1:
            raise ValueError("数量须≥1")
        key = (g, sz, st)
        avail_raw = int(running.get(key, 0))
        avail = max(0, avail_raw)
        if q > avail:
            raise ValueError(
                f"{MSG_UNIFORM_OUTBOUND_STOCK_SHORTAGE}"
                f"（{_gender_label(g)} {sz}码 {_style_label(st)}，当前仅剩 {avail} 件）"
            )
        running[key] = avail_raw - q
        normalized.append((g, sz, st, q))

    batch = UniformBatchOutbound(
        created_by_user_id=current_user.id,
        outbound_date=to_cn_naive(payload.outbound_date),
        note=(payload.note or "").strip() or None,
    )
    db.add(batch)
    await db.flush()

    for g, sz, st, q in normalized:
        db.add(
            UniformBatchOutboundLine(
                batch_id=batch.id,
                gender=g,
                size=sz,
                style=st,
                quantity=q,
            )
        )
    await db.commit()
    await db.refresh(batch)
    return await _batch_to_out(db, batch)


async def _batch_to_out(db: AsyncSession, batch: UniformBatchOutbound) -> UniformBatchOutboundOut:
    creator_name = None
    if batch.created_by_user_id:
        u = await db.get(User, batch.created_by_user_id)
        creator_name = u.name if u else None
    lr = await db.execute(select(UniformBatchOutboundLine).where(UniformBatchOutboundLine.batch_id == batch.id))
    lines = list(lr.scalars().all())
    return UniformBatchOutboundOut(
        id=batch.id,
        created_by_user_id=batch.created_by_user_id,
        created_by_name=creator_name,
        outbound_date=batch.outbound_date,
        note=batch.note,
        created_at=batch.created_at,
        lines=[UniformBatchLineOut(gender=x.gender, size=x.size, style=x.style, quantity=x.quantity) for x in lines],
    )


async def list_uniform_batch_outbounds(
    db: AsyncSession,
    *,
    creator_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[UniformBatchOutboundOut]:
    limit = min(max(limit, 1), 500)
    stmt = select(UniformBatchOutbound, User.name).outerjoin(User, User.id == UniformBatchOutbound.created_by_user_id)
    if creator_name and creator_name.strip():
        stmt = stmt.where(User.name.ilike(f"%{creator_name.strip()}%"))
    if start_date:
        stmt = stmt.where(UniformBatchOutbound.outbound_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(UniformBatchOutbound.outbound_date <= datetime.fromisoformat(end_date + "T23:59:59"))
    stmt = stmt.order_by(UniformBatchOutbound.outbound_date.desc(), UniformBatchOutbound.id.desc()).limit(limit)
    result = await db.execute(stmt)
    out: list[UniformBatchOutboundOut] = []
    for batch, cname in result.all():
        b = await _batch_to_out(db, batch)
        out.append(b.model_copy(update={"created_by_name": cname}))
    return out

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.office_batch_outbound import OfficeBatchOutbound
from app.models.office_issue_record import OfficeIssueRecord
from app.models.office_item import OfficeItem
from app.models.user import User
from app.schemas.office_batch_outbound import BatchOutboundCreate, BatchOutboundLineOut, BatchOutboundOut
from app.utils.china_time import to_cn_naive
from app.services.office_inventory_service import (
    create_low_stock_message_if_not_exists,
    get_office_item,
    list_current_stock,
    list_office_items,
)
from app.services.role_service import get_role_by_code


async def create_batch_outbound(db: AsyncSession, payload: BatchOutboundCreate, current_user: User) -> OfficeBatchOutbound:
    if not payload.lines:
        raise ValueError("出库明细不能为空")
    items = await list_office_items(db)
    item_map = {it.id: it for it in items}
    stock_list = await list_current_stock(db)
    stock_by_item = {s.item_id: s for s in stock_list}
    office_admin_role = await get_role_by_code(db, "office_admin")
    from app.models.user_role import UserRole
    admin_ids: list[int] = []
    if office_admin_role:
        r = await db.execute(select(UserRole.user_id).where(UserRole.role_id == office_admin_role.id))
        admin_ids = [int(x) for x in r.scalars().all()]
    if not admin_ids:
        r = await db.execute(select(User.id))
        admin_ids = [int(x) for x in r.scalars().all()]

    batch = OfficeBatchOutbound(
        created_by_user_id=current_user.id,
        outbound_date=to_cn_naive(payload.outbound_date),
        note=payload.note,
    )
    db.add(batch)
    await db.flush()

    running_stock: dict[int, float] = {}
    for item_id, s in stock_by_item.items():
        running_stock[item_id] = float(s.current_stock)

    for line in payload.lines:
        item = item_map.get(line.item_id)
        if not item:
            raise ValueError(f"物品 ID {line.item_id} 不存在")
        available = running_stock.get(line.item_id, 0.0)
        qty = float(line.quantity)
        if qty > available:
            raise ValueError(f"物品「{item.name}」领用数量超过库存，当前仅剩 {available}")
        unit_price = float(item.price or item.accounting_price or 0.0)
        amount = qty * unit_price
        rec = OfficeIssueRecord(
            batch_id=batch.id,
            item_id=line.item_id,
            receiver_user_id=current_user.id,
            receiver_department_id=current_user.department_id,
            receiver_department_name=current_user.department_name or "批量出库",
            issue_date=to_cn_naive(payload.outbound_date),
            quantity=qty,
            unit_price=unit_price,
            amount=amount,
            note=payload.note,
            created_by_user_id=current_user.id,
        )
        db.add(rec)
        running_stock[line.item_id] = running_stock.get(line.item_id, 0.0) - qty
        remain = running_stock[line.item_id]
        safety = float(item.safety_stock or 0.0)
        if remain < safety:
            for aid in admin_ids:
                await create_low_stock_message_if_not_exists(
                    db, receiver_user_id=aid,
                    item_id=line.item_id, item_name=item.name,
                    unit=item.unit, current_stock=remain,
                    safety_stock=safety, model=item.model,
                )

    await db.commit()
    await db.refresh(batch)
    return batch


async def get_batch_outbound_by_id(db: AsyncSession, batch_id: int) -> BatchOutboundOut | None:
    rows = await list_batch_outbounds(db)
    for r in rows:
        if r.id == batch_id:
            return r
    return None


async def list_batch_outbounds(
    db: AsyncSession,
    creator_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[BatchOutboundOut]:
    limit = min(max(limit, 1), 500)
    stmt = (
        select(OfficeBatchOutbound, User.name)
        .outerjoin(User, User.id == OfficeBatchOutbound.created_by_user_id)
        .order_by(OfficeBatchOutbound.outbound_date.desc(), OfficeBatchOutbound.id.desc())
        .limit(limit)
    )
    if creator_name and creator_name.strip():
        stmt = stmt.where(User.name.ilike(f"%{creator_name.strip()}%"))
    if start_date:
        stmt = stmt.where(OfficeBatchOutbound.outbound_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(OfficeBatchOutbound.outbound_date <= datetime.fromisoformat(end_date + "T23:59:59"))
    result = await db.execute(stmt)
    rows = result.all()
    item_map: dict[int, OfficeItem | None] = {}
    out: list[BatchOutboundOut] = []
    for batch, creator_name_val in rows:
        issue_stmt = select(OfficeIssueRecord).where(OfficeIssueRecord.batch_id == batch.id)
        issues_result = await db.execute(issue_stmt)
        issues = list(issues_result.scalars().all())
        lines_out: list[BatchOutboundLineOut] = []
        for iss in issues:
            if iss.item_id not in item_map:
                it = await get_office_item(db, iss.item_id)
                item_map[iss.item_id] = it
            it = item_map[iss.item_id]
            iname = it.name if it else "?"
            iunit = it.unit if it else ""
            lines_out.append(BatchOutboundLineOut(
                item_id=iss.item_id,
                item_name=iname,
                unit=iunit,
                quantity=float(iss.quantity),
                unit_price=float(iss.unit_price),
                amount=float(iss.amount),
            ))
        out.append(BatchOutboundOut(
            id=batch.id,
            created_by_user_id=batch.created_by_user_id,
            created_by_name=creator_name_val,
            outbound_date=batch.outbound_date,
            note=batch.note,
            created_at=batch.created_at,
            lines=lines_out,
        ))
    return out

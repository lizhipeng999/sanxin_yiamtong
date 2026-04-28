from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_issue_record import OfficeIssueRecord
from app.models.office_item import OfficeItem
from app.models.office_item_create_record import OfficeItemCreateRecord
from app.models.office_purchase_record import OfficePurchaseRecord
from app.models.office_stock_snapshot import OfficeStockSnapshot
from app.models.user import User
from app.models.user_role import UserRole
from app.schemas.office_inventory import OfficeCurrentStockOut
from app.schemas.office_issue import OfficeIssueCreate
from app.schemas.office_item import OfficeItemCreate, OfficeItemUpdate
from app.schemas.office_purchase import OfficePurchaseCreate
from app.utils.china_time import to_cn_naive
from app.services.message_service import (
    create_low_stock_message_if_not_exists,
    delete_low_stock_messages_for_item,
    purge_orphan_low_stock_messages,
)
from app.services.ding_issue_notify import notify_issue_submitted
from app.services.office_warning_service import office_message_receiver_user_ids
from app.services.role_service import get_role_by_code


async def create_office_item(
    db: AsyncSession,
    payload: OfficeItemCreate,
    *,
    created_by_user_id: int | None = None,
    created_by_name: str | None = None,
) -> OfficeItem:
    name_norm = (payload.name or "").strip()
    model_norm = (payload.model or "").strip() or "/"
    stmt = select(OfficeItem).where(
        OfficeItem.name == name_norm,
        OfficeItem.model == model_norm,
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        raise ValueError("物品已有，不可新增")
    item = OfficeItem(**payload.model_dump())
    db.add(item)
    await db.flush()
    rec = OfficeItemCreateRecord(
        item_id=item.id,
        created_by_user_id=created_by_user_id,
        created_by_name=created_by_name or None,
        item_name=item.name,
        unit=item.unit,
        model=item.model or "/",
        price=item.price,
        accounting_price=item.accounting_price,
        safety_stock=item.safety_stock,
        note=item.note,
    )
    db.add(rec)
    await db.commit()
    await db.refresh(item)
    return item


async def list_office_items(db: AsyncSession) -> list[OfficeItem]:
    result = await db.execute(select(OfficeItem).order_by(OfficeItem.id.asc()))
    return list(result.scalars().all())


async def update_office_item(db: AsyncSession, item_id: int, payload: OfficeItemUpdate) -> OfficeItem | None:
    result = await db.execute(select(OfficeItem).where(OfficeItem.id == item_id))
    item = result.scalar_one_or_none()
    if item is None:
        return None
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    await db.commit()
    await db.refresh(item)
    return item


async def get_office_item(db: AsyncSession, item_id: int) -> OfficeItem | None:
    result = await db.execute(select(OfficeItem).where(OfficeItem.id == item_id))
    return result.scalar_one_or_none()


async def delete_office_item(db: AsyncSession, item_id: int) -> bool:
    result = await db.execute(select(OfficeItem).where(OfficeItem.id == item_id))
    item = result.scalar_one_or_none()
    if item is None:
        return False
    await db.delete(item)
    await db.commit()
    return True


async def list_item_create_records_with_filter(
    db: AsyncSession,
    *,
    creator_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[dict]:
    from datetime import datetime, timedelta

    limit = min(max(limit, 1), 500)
    stmt = (
        select(OfficeItemCreateRecord)
        .order_by(OfficeItemCreateRecord.created_at.desc())
        .limit(limit)
    )
    if creator_name and creator_name.strip():
        stmt = stmt.where(OfficeItemCreateRecord.created_by_name.ilike(f"%{creator_name.strip()}%"))
    if start_date:
        try:
            stmt = stmt.where(OfficeItemCreateRecord.created_at >= datetime.strptime(start_date[:10], "%Y-%m-%d"))
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date[:10], "%Y-%m-%d") + timedelta(days=1)
            stmt = stmt.where(OfficeItemCreateRecord.created_at < end_dt)
        except ValueError:
            pass
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "item_id": r.item_id,
            "created_by_name": r.created_by_name,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "item_name": r.item_name,
            "unit": r.unit,
            "model": r.model,
            "price": r.price,
            "accounting_price": r.accounting_price,
            "safety_stock": r.safety_stock,
            "note": r.note,
        }
        for r in rows
    ]


async def create_purchase_record(
    db: AsyncSession,
    payload: OfficePurchaseCreate,
    current_user_id: int | None,
) -> OfficePurchaseRecord:
    item = await get_office_item(db, payload.item_id)
    if item is None:
        raise ValueError("office item not found")

    unit_price = float(item.price or 0)
    amount = float(payload.quantity) * unit_price
    record = OfficePurchaseRecord(
        item_id=payload.item_id,
        purchaser_user_id=payload.purchaser_user_id,
        purchase_date=to_cn_naive(payload.purchase_date),
        quantity=float(payload.quantity),
        unit_price=unit_price,
        amount=amount,
        note=payload.note,
        created_by_user_id=current_user_id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    stock_list = await list_current_stock(db)
    stock_by_item = {s.item_id: s for s in stock_list}
    stock_info = stock_by_item.get(payload.item_id)
    if stock_info and not stock_info.needs_restock:
        await delete_low_stock_messages_for_item(db, payload.item_id)

    return record


async def list_purchase_records(db: AsyncSession) -> list[OfficePurchaseRecord]:
    result = await db.execute(select(OfficePurchaseRecord).order_by(OfficePurchaseRecord.purchase_date.desc()))
    return list(result.scalars().all())


async def create_purchase_batch(
    db: AsyncSession,
    lines: list[dict],
    purchase_date,
    note: str | None,
    current_user_id: int | None,
) -> list[OfficePurchaseRecord]:
    records = []
    for line in lines:
        item_id = line["item_id"]
        quantity = float(line["quantity"])
        item = await get_office_item(db, item_id)
        if not item:
            raise ValueError(f"物品 ID {item_id} 不存在")
        up = float(item.price or 0)
        amount = quantity * up
        line_note = line.get("note") if isinstance(line.get("note"), str) else note
        rec = OfficePurchaseRecord(
            item_id=item_id,
            purchaser_user_id=current_user_id,
            purchase_date=to_cn_naive(purchase_date),
            quantity=quantity,
            unit_price=up,
            amount=amount,
            note=line_note,
            created_by_user_id=current_user_id,
        )
        db.add(rec)
        await db.flush()
        records.append(rec)

        stock_list = await list_current_stock(db)
        stock_by_item = {s.item_id: s for s in stock_list}
        stock_info = stock_by_item.get(item_id)
        if stock_info and not stock_info.needs_restock:
            await delete_low_stock_messages_for_item(db, item_id)

    await db.commit()
    for r in records:
        await db.refresh(r)
    return records


async def list_purchase_records_with_filter(
    db: AsyncSession,
    creator_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 30,
) -> list[dict]:
    from datetime import datetime
    from app.models.user import User
    limit = min(max(limit, 1), 500)
    stmt = (
        select(OfficePurchaseRecord, OfficeItem.name, User.name.label("creator_name"))
        .join(OfficeItem, OfficeItem.id == OfficePurchaseRecord.item_id)
        .outerjoin(User, User.id == OfficePurchaseRecord.created_by_user_id)
        .order_by(OfficePurchaseRecord.purchase_date.desc(), OfficePurchaseRecord.id.desc())
        .limit(limit)
    )
    if creator_name and creator_name.strip():
        kw = creator_name.strip()
        user_ids_stmt = select(User.id).where(User.name.ilike(f"%{kw}%"))
        user_ids = [r for r in (await db.execute(user_ids_stmt)).scalars().all()]
        if user_ids:
            stmt = stmt.where(OfficePurchaseRecord.created_by_user_id.in_(user_ids))
        else:
            stmt = stmt.where(OfficePurchaseRecord.created_by_user_id == -1)
    if start_date:
        stmt = stmt.where(OfficePurchaseRecord.purchase_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(OfficePurchaseRecord.purchase_date <= datetime.fromisoformat(end_date + "T23:59:59"))
    result = await db.execute(stmt)
    rows = result.all()
    return [
        {
            "id": r[0].id,
            "item_id": r[0].item_id,
            "item_name": r[1],
            "quantity": float(r[0].quantity),
            "unit_price": float(r[0].unit_price),
            "amount": float(r[0].amount),
            "purchase_date": r[0].purchase_date,
            "created_by_name": r[2],
            "created_at": r[0].created_at,
        }
        for r in rows
    ]


async def create_issue_record(
    db: AsyncSession,
    payload: OfficeIssueCreate,
    current_user: User,
) -> OfficeIssueRecord:
    item = await get_office_item(db, payload.item_id)
    if item is None:
        raise ValueError("office item not found")

    stock_list = await list_current_stock(db)
    stock_by_item = {s.item_id: s for s in stock_list}
    stock_info = stock_by_item.get(payload.item_id)
    available = float(stock_info.current_stock) if stock_info else 0.0
    if float(payload.quantity) > available:
        qty_str = f"{available:.0f}" if available == int(available) else f"{available:.2f}"
        raise ValueError(f"领用数量超过库存，当前库存仅剩 {qty_str}")

    receiver_user = None
    if payload.receiver_user_id is not None:
        result = await db.execute(select(User).where(User.id == payload.receiver_user_id))
        receiver_user = result.scalar_one_or_none()

    receiver_department_id = payload.receiver_department_id
    receiver_department_name = payload.receiver_department_name
    if receiver_user is not None:
        receiver_department_id = receiver_department_id or receiver_user.department_id
        receiver_department_name = receiver_department_name or receiver_user.department_name

    receiver_user_id = payload.receiver_user_id or current_user.id
    if receiver_department_id is None:
        receiver_department_id = current_user.department_id
    if receiver_department_name is None:
        receiver_department_name = current_user.department_name

    unit_price = float(
        payload.unit_price
        if payload.unit_price is not None
        else (item.price or item.accounting_price or 0.0)
    )
    amount = float(payload.amount if payload.amount is not None else payload.quantity * unit_price)
    record = OfficeIssueRecord(
        item_id=payload.item_id,
        receiver_user_id=receiver_user_id,
        receiver_department_id=receiver_department_id,
        receiver_department_name=receiver_department_name,
        issue_date=to_cn_naive(payload.issue_date),
        quantity=float(payload.quantity),
        unit_price=unit_price,
        amount=amount,
        note=payload.note,
        created_by_user_id=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    new_stock_list = await list_current_stock(db)
    new_stock_by_item = {s.item_id: s for s in new_stock_list}
    new_stock = new_stock_by_item.get(payload.item_id)
    if new_stock and new_stock.needs_restock:
        office_admin_role = await get_role_by_code(db, "office_admin")
        admin_ids: list[int] = []
        if office_admin_role:
            admin_result = await db.execute(
                select(UserRole.user_id).where(UserRole.role_id == office_admin_role.id)
            )
            admin_ids = list(admin_result.scalars().all())
        if not admin_ids:
            all_users = await db.execute(select(User.id))
            admin_ids = [r for r in all_users.scalars().all()]
        for admin_id in admin_ids:
            await create_low_stock_message_if_not_exists(
                db,
                receiver_user_id=int(admin_id),
                item_id=payload.item_id,
                item_name=new_stock.item_name,
                unit=new_stock.unit,
                current_stock=new_stock.current_stock,
                safety_stock=new_stock.safety_stock,
                model=new_stock.model,
            )

    # 领用登记：提交成功后给指定钉钉用户发工作通知（可选，不配置则自动跳过）
    try:
        receiver_name = receiver_user.name if receiver_user and receiver_user.name else (current_user.name or "")
        model_suffix = ""
        if item.model and str(item.model).strip() and str(item.model).strip() != "/":
            model_suffix = f"（{str(item.model).strip()}）"
        qty = float(payload.quantity)
        qty_str = str(int(qty)) if qty == int(qty) else str(qty)
        items_detail = f"「{item.name}{model_suffix}」（数量：{qty_str}{item.unit}）"
        await notify_issue_submitted(
            db=db,
            department_name=record.receiver_department_name,
            person_name=receiver_name,
            items_detail=items_detail,
            issue_time=payload.issue_date,
        )
    except Exception:
        # 通知失败不影响领用业务
        pass

    return record


async def list_issue_records(db: AsyncSession) -> list[OfficeIssueRecord]:
    result = await db.execute(select(OfficeIssueRecord).order_by(OfficeIssueRecord.issue_date.desc()))
    return list(result.scalars().all())


async def create_issue_batch(
    db: AsyncSession,
    lines: list[dict],
    issue_date,
    note: str | None,
    current_user: User,
) -> list[OfficeIssueRecord]:
    """批量创建领用记录，使用当前用户作为领用人。"""
    stock_list = await list_current_stock(db)
    stock_by_item = {s.item_id: s for s in stock_list}
    running_stock: dict[int, float] = {s.item_id: float(s.current_stock) for s in stock_list}
    records: list[OfficeIssueRecord] = []
    dept_id = current_user.department_id
    dept_name = current_user.department_name or "领用登记"
    notify_parts: list[str] = []

    for line in lines:
        item_id = line["item_id"]
        quantity = float(line["quantity"])
        unit_price = line.get("unit_price")
        item = await get_office_item(db, item_id)
        if not item:
            raise ValueError(f"物品 ID {item_id} 不存在")
        available = running_stock.get(item_id, 0.0)
        if quantity > available:
            raise ValueError(f"物品「{item.name}」领用数量超过库存，当前仅剩 {available}")
        up = float(unit_price) if unit_price is not None else float(item.price or item.accounting_price or 0)
        amount = quantity * up
        rec = OfficeIssueRecord(
            item_id=item_id,
            receiver_user_id=current_user.id,
            receiver_department_id=dept_id,
            receiver_department_name=dept_name,
            issue_date=to_cn_naive(issue_date),
            quantity=quantity,
            unit_price=up,
            amount=amount,
            note=note,
            created_by_user_id=current_user.id,
        )
        db.add(rec)
        await db.flush()
        records.append(rec)
        model_suffix = ""
        if item.model and str(item.model).strip() and str(item.model).strip() != "/":
            model_suffix = f"（{str(item.model).strip()}）"
        qty_str = str(int(quantity)) if quantity == int(quantity) else str(quantity)
        notify_parts.append(f"「{item.name}{model_suffix}」（数量：{qty_str}{item.unit}）")
        running_stock[item_id] = running_stock.get(item_id, 0) - quantity
        remain = running_stock[item_id]
        safety = float(item.safety_stock or 0)
        if remain < safety:
            office_admin_role = await get_role_by_code(db, "office_admin")
            admin_ids: list[int] = []
            if office_admin_role:
                r = await db.execute(select(UserRole.user_id).where(UserRole.role_id == office_admin_role.id))
                admin_ids = [int(x) for x in r.scalars().all()]
            if not admin_ids:
                r = await db.execute(select(User.id))
                admin_ids = [int(x) for x in r.scalars().all()]
            for aid in admin_ids:
                await create_low_stock_message_if_not_exists(
                    db, receiver_user_id=aid,
                    item_id=item_id, item_name=item.name,
                    unit=item.unit, current_stock=remain,
                    safety_stock=safety, model=item.model,
                )

    await db.commit()
    for r in records:
        await db.refresh(r)

    try:
        items_detail = "；".join(notify_parts) if notify_parts else "办公用品"
        await notify_issue_submitted(
            db=db,
            department_name=dept_name,
            person_name=current_user.name,
            items_detail=items_detail,
            issue_time=issue_date,
        )
    except Exception:
        pass

    return records


async def list_issue_records_with_filter(
    db: AsyncSession,
    creator_name: str | None = None,
    department_name: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int | None = 30,
) -> list[dict]:
    from datetime import datetime

    stmt = (
        select(OfficeIssueRecord, OfficeItem.name, User.name.label("creator_name"))
        .join(OfficeItem, OfficeItem.id == OfficeIssueRecord.item_id)
        .outerjoin(User, User.id == OfficeIssueRecord.created_by_user_id)
    )
    if creator_name and creator_name.strip():
        kw = creator_name.strip()
        user_ids_stmt = select(User.id).where(User.name.ilike(f"%{kw}%"))
        user_ids = [r for r in (await db.execute(user_ids_stmt)).scalars().all()]
        if user_ids:
            stmt = stmt.where(OfficeIssueRecord.created_by_user_id.in_(user_ids))
        else:
            stmt = stmt.where(OfficeIssueRecord.created_by_user_id == -1)
    if department_name and department_name.strip():
        stmt = stmt.where(
            OfficeIssueRecord.receiver_department_name.ilike(f"%{department_name.strip()}%")
        )
    if start_date:
        stmt = stmt.where(OfficeIssueRecord.issue_date >= datetime.fromisoformat(start_date + "T00:00:00"))
    if end_date:
        stmt = stmt.where(OfficeIssueRecord.issue_date <= datetime.fromisoformat(end_date + "T23:59:59"))
    stmt = stmt.order_by(OfficeIssueRecord.issue_date.desc(), OfficeIssueRecord.id.desc())
    if limit is not None:
        if limit < 1:
            raise ValueError("limit 须 >= 1")
        stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = result.all()
    return [
        {
            "id": r[0].id,
            "item_id": r[0].item_id,
            "item_name": r[1],
            "quantity": float(r[0].quantity),
            "unit_price": float(r[0].unit_price),
            "amount": float(r[0].amount),
            "issue_date": r[0].issue_date,
            "receiver_department_name": r[0].receiver_department_name,
            "created_by_name": r[2],
            "created_at": r[0].created_at,
        }
        for r in rows
    ]


async def create_stock_snapshot(
    db: AsyncSession,
    *,
    item_id: int,
    snapshot_date,
    quantity: float,
    note: str | None,
    current_user_id: int | None,
) -> OfficeStockSnapshot:
    item = await get_office_item(db, item_id)
    if item is None:
        raise ValueError("office item not found")
    snapshot = OfficeStockSnapshot(
        item_id=item_id,
        snapshot_date=snapshot_date,
        quantity=float(quantity),
        note=note,
        created_by_user_id=current_user_id,
    )
    db.add(snapshot)
    await db.commit()
    await db.refresh(snapshot)
    return snapshot


async def list_current_stock(db: AsyncSession) -> list[OfficeCurrentStockOut]:
    items = await list_office_items(db)
    purchase_result = await db.execute(select(OfficePurchaseRecord))
    issue_result = await db.execute(select(OfficeIssueRecord))
    snapshot_result = await db.execute(
        select(OfficeStockSnapshot).order_by(OfficeStockSnapshot.item_id.asc(), OfficeStockSnapshot.snapshot_date.desc())
    )

    purchases_by_item: dict[int, list[OfficePurchaseRecord]] = defaultdict(list)
    issues_by_item: dict[int, list[OfficeIssueRecord]] = defaultdict(list)
    latest_snapshot_by_item: dict[int, OfficeStockSnapshot] = {}

    for record in purchase_result.scalars().all():
        purchases_by_item[record.item_id].append(record)
    for record in issue_result.scalars().all():
        issues_by_item[record.item_id].append(record)
    for snapshot in snapshot_result.scalars().all():
        if snapshot.item_id not in latest_snapshot_by_item:
            latest_snapshot_by_item[snapshot.item_id] = snapshot

    output: list[OfficeCurrentStockOut] = []
    for item in items:
        snapshot = latest_snapshot_by_item.get(item.id)
        base_qty = float(snapshot.quantity) if snapshot else 0.0
        snapshot_date = snapshot.snapshot_date if snapshot else None

        purchase_total = 0.0
        for record in purchases_by_item.get(item.id, []):
            if snapshot_date is None or record.purchase_date >= snapshot_date:
                purchase_total += float(record.quantity)

        issue_total = 0.0
        for record in issues_by_item.get(item.id, []):
            if snapshot_date is None or record.issue_date >= snapshot_date:
                issue_total += float(record.quantity)

        current_stock = base_qty + purchase_total - issue_total
        output.append(
            OfficeCurrentStockOut(
                item_id=item.id,
                item_name=item.name,
                unit=item.unit,
                model=item.model,
                current_stock=current_stock,
                safety_stock=float(item.safety_stock or 0.0),
                needs_restock=current_stock < float(item.safety_stock or 0.0),
            )
        )

    return output


async def sync_low_stock_messages(db: AsyncSession) -> tuple[int, int]:
    """
    先清除关联物品已不存在的低库存消息，再为当前低库存物品创建预警。
    收件人与部门费用预警一致：office_admin + system_admin，无则全员。
    返回 (低库存物品种类数, 清除的孤立消息条数)。
    """
    orphan_cleared = await purge_orphan_low_stock_messages(db, commit=True)
    stock_list = await list_current_stock(db)
    receiver_ids = await office_message_receiver_user_ids(db)
    count = 0
    for s in stock_list:
        if s.needs_restock:
            count += 1
            for admin_id in receiver_ids:
                await create_low_stock_message_if_not_exists(
                    db,
                    receiver_user_id=admin_id,
                    item_id=s.item_id,
                    item_name=s.item_name,
                    unit=s.unit,
                    current_stock=s.current_stock,
                    safety_stock=s.safety_stock,
                    model=s.model,
                )
    return count, orphan_cleared

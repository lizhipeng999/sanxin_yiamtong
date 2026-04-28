from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.maintenance_ticket import MaintenanceTicket
from app.models.user import User
from app.schemas.maintenance import (
    MaintenanceSeatOverlayItem,
    MaintenanceTicketComplete,
    MaintenanceTicketCreate,
    MaintenanceTicketOut,
    MaintenanceTicketRate,
)
from app.services.ding_repair_notify import notify_repair_ticket_created


def _utc_naive(dt: datetime) -> datetime:
    """统一存 UTC naive，避免 SQLite 等时区语义混乱。"""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _out(row: MaintenanceTicket) -> MaintenanceTicketOut:
    return MaintenanceTicketOut.model_validate(row)


async def create_ticket(
    db: AsyncSession,
    payload: MaintenanceTicketCreate,
    applicant: User,
) -> MaintenanceTicketOut:
    name = (applicant.name or "").strip() or "未命名"
    applicant_department = (applicant.department_name or "").strip() or None

    slot_key = (payload.seat_slot_key or "").strip() or None
    if slot_key and len(slot_key) > 128:
        slot_key = slot_key[:128]

    row = MaintenanceTicket(
        applicant_user_id=applicant.id,
        applicant_name=name,
        applicant_department=applicant_department,
        floor=payload.floor.strip(),
        seat_number=payload.seat_number.strip(),
        fault_description=payload.fault_description.strip(),
        expected_repair_at=_utc_naive(payload.expected_repair_at),
        status="open",
        seat_slot_key=slot_key,
        channel=payload.channel,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    await notify_repair_ticket_created(
        db=db,
        ticket_id=row.id,
        applicant_name=name,
        floor=row.floor,
        seat_number=row.seat_number,
        fault_summary=row.fault_description,
        expected_repair_at=row.expected_repair_at,
        channel=payload.channel,
    )
    return _out(row)


async def list_my_tickets(db: AsyncSession, user_id: int, channel: str = "it") -> list[MaintenanceTicketOut]:
    ch = (channel or "it").strip().lower()
    if ch not in ("it", "daily"):
        ch = "it"
    r = await db.execute(
        select(MaintenanceTicket)
        .where(
            MaintenanceTicket.applicant_user_id == user_id,
            MaintenanceTicket.channel == ch,
        )
        .order_by(MaintenanceTicket.id.desc())
    )
    rows = r.scalars().all()
    return [_out(x) for x in rows]


async def list_all_tickets(db: AsyncSession, channel: str = "it") -> list[MaintenanceTicketOut]:
    ch = (channel or "it").strip().lower()
    if ch not in ("it", "daily"):
        ch = "it"
    r = await db.execute(
        select(MaintenanceTicket)
        .where(MaintenanceTicket.channel == ch)
        .order_by(MaintenanceTicket.id.desc())
    )
    rows = r.scalars().all()
    return [_out(x) for x in rows]


async def get_ticket(db: AsyncSession, ticket_id: int) -> MaintenanceTicket | None:
    r = await db.execute(select(MaintenanceTicket).where(MaintenanceTicket.id == ticket_id))
    return r.scalar_one_or_none()


async def complete_ticket(
    db: AsyncSession,
    ticket_id: int,
    payload: MaintenanceTicketComplete,
    handler: User,
) -> MaintenanceTicketOut:
    row = await get_ticket(db, ticket_id)
    if row is None:
        raise ValueError("工单不存在")
    if row.status != "open":
        raise ValueError("仅待处理中的工单可提交处理结果")
    row.handler_result = payload.handler_result.strip()
    row.handled_by_user_id = handler.id
    row.handled_at = datetime.utcnow()
    row.status = "awaiting_rating"
    row.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def rate_ticket(
    db: AsyncSession,
    ticket_id: int,
    payload: MaintenanceTicketRate,
    applicant: User,
) -> MaintenanceTicketOut:
    row = await get_ticket(db, ticket_id)
    if row is None:
        raise ValueError("工单不存在")
    if row.applicant_user_id != applicant.id:
        raise ValueError("仅提报人可评价")
    if row.status != "awaiting_rating":
        raise ValueError("当前状态不可评价")
    row.rating = payload.rating
    comment = (payload.rating_comment or "").strip()
    row.rating_comment = comment or None
    row.rated_at = datetime.utcnow()
    row.status = "closed"
    row.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def list_seat_overlay(db: AsyncSession) -> list[MaintenanceSeatOverlayItem]:
    """供电子卡位图展示：未完结且已绑定工位 slot 的工单（评价结案后不再返回）。"""
    r = await db.execute(
        select(MaintenanceTicket.seat_slot_key, MaintenanceTicket.status, MaintenanceTicket.channel).where(
            MaintenanceTicket.seat_slot_key.isnot(None),
            MaintenanceTicket.seat_slot_key != "",
            MaintenanceTicket.status.in_(["open", "awaiting_rating"]),
        )
    )
    by_status: dict[str, str] = {}
    keys_it: set[str] = set()
    keys_daily: set[str] = set()
    for key, st, ch_raw in r.all():
        if not key:
            continue
        k = key.strip()
        if not k:
            continue
        ch = (ch_raw or "it").strip().lower()
        if ch not in ("it", "daily"):
            ch = "it"
        if ch == "daily":
            keys_daily.add(k)
        else:
            keys_it.add(k)
        if k not in by_status:
            by_status[k] = st
        elif st == "awaiting_rating" or by_status[k] == "awaiting_rating":
            by_status[k] = "awaiting_rating"
        else:
            by_status[k] = st
    all_keys = sorted(set(by_status.keys()))
    out: list[MaintenanceSeatOverlayItem] = []
    for k in all_keys:
        has_it = k in keys_it
        has_daily = k in keys_daily
        out.append(
            MaintenanceSeatOverlayItem(
                seat_slot_key=k,
                status=by_status[k],
                has_it=has_it,
                has_daily=has_daily,
            )
        )
    return out

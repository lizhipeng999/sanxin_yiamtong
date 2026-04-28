from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meeting_room_booking import MeetingRoomBooking
from app.models.user import User
from app.schemas.meeting_room import MeetingRoomBookingOut, MeetingRoomDayScheduleItemOut
from app.services.role_service import user_has_any_role
from app.utils.china_time import beijing_day_end_exclusive_naive, beijing_day_start_naive, isoformat_cn_naive, now_cn_naive, to_cn_naive

# 与电子工位图会议中文名一致：10F 1/2/3 号会议室，11F 会议室
MEETING_ROOM_NAMES: dict[int, str] = {
    1: "11F · 会议室",
    2: "10F · 1号会议室",
    3: "10F · 2号会议室",
    4: "10F · 3号会议室",
}


def _room_name(room_id: int) -> str:
    return MEETING_ROOM_NAMES.get(room_id, f"会议室 {room_id}")


def parse_cn_datetime(s: str) -> datetime:
    s = (s or "").strip()
    if not s:
        raise ValueError("时间不能为空")
    # 支持 "2025-04-17T09:00:00" / "2025-04-17 09:00:00" / 带 Z 或 +08:00
    s_norm = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s_norm)
    except ValueError as e:
        raise ValueError("时间格式无效，请使用 ISO8601") from e
    return to_cn_naive(dt)


def _assert_half_hour_slot(dt: datetime) -> None:
    if dt.second != 0 or dt.microsecond != 0:
        raise ValueError("时间须精确到分钟（秒须为 0）")
    if dt.minute not in (0, 30):
        raise ValueError("时间须以半小时为最小单位（分钟仅能为 0 或 30）")


def _booking_to_out(row: MeetingRoomBooking) -> MeetingRoomBookingOut:
    return MeetingRoomBookingOut(
        id=row.id,
        room_id=row.room_id,
        room_name=_room_name(row.room_id),
        user_id=row.user_id,
        borrower_name=row.borrower_name,
        department_id=row.department_id,
        department_name=row.department_name,
        start_at=isoformat_cn_naive(row.start_at) or "",
        end_at=isoformat_cn_naive(row.end_at) or "",
        submitted_at=isoformat_cn_naive(row.created_at) or "",
        status=row.status,  # type: ignore[arg-type]
        cancelled_at=isoformat_cn_naive(row.cancelled_at),
    )


async def create_booking(
    db: AsyncSession,
    *,
    room_id: int,
    start_at: datetime,
    end_at: datetime,
    user: User,
) -> MeetingRoomBookingOut:
    if room_id < 1 or room_id > 4:
        raise ValueError("会议室编号须为 1–4")
    _assert_half_hour_slot(start_at)
    _assert_half_hour_slot(end_at)
    if start_at >= end_at:
        raise ValueError("结束时间须晚于开始时间")
    if end_at - start_at < timedelta(minutes=30):
        raise ValueError("单次预约至少 30 分钟")

    overlap_stmt = (
        select(MeetingRoomBooking.id)
        .where(
            MeetingRoomBooking.room_id == room_id,
            MeetingRoomBooking.status == "active",
            MeetingRoomBooking.start_at < end_at,
            MeetingRoomBooking.end_at > start_at,
        )
        .limit(1)
    )
    overlap_res = await db.execute(overlap_stmt)
    if overlap_res.scalar_one_or_none() is not None:
        raise ValueError("该会议室在所选时段已有他人预约，请更换会议室或调整时间段后再试。")

    row = MeetingRoomBooking(
        room_id=room_id,
        user_id=user.id,
        borrower_name=user.name,
        department_id=user.department_id,
        department_name=user.department_name,
        start_at=start_at,
        end_at=end_at,
        status="active",
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _booking_to_out(row)


async def list_bookings_query(
    db: AsyncSession,
    *,
    department_name: str | None,
    borrower_name: str | None,
    submitted_from: datetime | None,
    submitted_to: datetime | None,
    booking_from: datetime | None,
    booking_to: datetime | None,
    room_id: int | None,
    include_cancelled: bool,
    limit: int = 200,
) -> list[MeetingRoomBookingOut]:
    stmt = select(MeetingRoomBooking)
    conds: list[Any] = []
    if not include_cancelled:
        conds.append(MeetingRoomBooking.status == "active")
    if department_name and department_name.strip():
        conds.append(MeetingRoomBooking.department_name.ilike(f"%{department_name.strip()}%"))
    if borrower_name and borrower_name.strip():
        conds.append(MeetingRoomBooking.borrower_name.ilike(f"%{borrower_name.strip()}%"))
    if submitted_from is not None:
        conds.append(MeetingRoomBooking.created_at >= submitted_from)
    if submitted_to is not None:
        conds.append(MeetingRoomBooking.created_at < submitted_to)
    if booking_from is not None:
        conds.append(MeetingRoomBooking.end_at > booking_from)
    if booking_to is not None:
        conds.append(MeetingRoomBooking.start_at < booking_to)
    if room_id is not None:
        conds.append(MeetingRoomBooking.room_id == room_id)
    if conds:
        stmt = stmt.where(and_(*conds))
    stmt = stmt.order_by(MeetingRoomBooking.created_at.desc()).limit(min(limit, 500))
    res = await db.execute(stmt)
    rows = list(res.scalars().all())
    return [_booking_to_out(r) for r in rows]


async def day_schedule(
    db: AsyncSession,
    *,
    day: str,
    room_id: int,
    include_cancelled: bool,
) -> list[MeetingRoomDayScheduleItemOut]:
    if room_id < 1 or room_id > 4:
        raise ValueError("会议室编号须为 1–4")
    day_start = beijing_day_start_naive(day)
    day_end = beijing_day_end_exclusive_naive(day)
    stmt = (
        select(MeetingRoomBooking)
        .where(
            MeetingRoomBooking.room_id == room_id,
            MeetingRoomBooking.start_at < day_end,
            MeetingRoomBooking.end_at > day_start,
        )
        .order_by(MeetingRoomBooking.start_at)
    )
    if not include_cancelled:
        stmt = stmt.where(MeetingRoomBooking.status == "active")
    res = await db.execute(stmt)
    rows = list(res.scalars().all())
    out: list[MeetingRoomDayScheduleItemOut] = []
    for r in rows:
        out.append(
            MeetingRoomDayScheduleItemOut(
                id=r.id,
                borrower_name=r.borrower_name,
                department_name=r.department_name,
                start_at=isoformat_cn_naive(r.start_at) or "",
                end_at=isoformat_cn_naive(r.end_at) or "",
                status=r.status,  # type: ignore[arg-type]
                submitted_at=isoformat_cn_naive(r.created_at) or "",
            )
        )
    return out


async def cancel_booking(
    db: AsyncSession,
    *,
    booking_id: int,
    current_user: User,
) -> MeetingRoomBookingOut:
    stmt = select(MeetingRoomBooking).where(MeetingRoomBooking.id == booking_id)
    res = await db.execute(stmt)
    row = res.scalar_one_or_none()
    if row is None:
        raise ValueError("预约不存在")
    if row.status != "active":
        raise ValueError("该预约已取消")
    is_admin = await user_has_any_role(db, current_user.id, ["office_admin", "system_admin"])
    if row.user_id != current_user.id and not is_admin:
        raise ValueError("仅本人或行政管理员可取消预约")

    row.status = "cancelled"
    row.cancelled_at = now_cn_naive()
    await db.commit()
    await db.refresh(row)
    return _booking_to_out(row)

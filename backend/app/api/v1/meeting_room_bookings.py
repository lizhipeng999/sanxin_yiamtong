from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.meeting_room import MeetingRoomBookingCreate, MeetingRoomBookingOut, MeetingRoomDayScheduleItemOut
from app.services.meeting_room_booking_service import (
    cancel_booking,
    create_booking,
    day_schedule,
    list_bookings_query,
    parse_cn_datetime,
)

router = APIRouter(prefix="/meeting-room-bookings", tags=["Meeting rooms / 会议室"])


def _opt_dt(s: str | None) -> datetime | None:
    if s is None or not str(s).strip():
        return None
    return parse_cn_datetime(str(s))


@router.post("", response_model=ApiResponse[MeetingRoomBookingOut])
async def post_booking(
    payload: MeetingRoomBookingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[MeetingRoomBookingOut]:
    try:
        start_at = parse_cn_datetime(payload.start_at)
        end_at = parse_cn_datetime(payload.end_at)
        data = await create_booking(db, room_id=payload.room_id, start_at=start_at, end_at=end_at, user=current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/query", response_model=ApiResponse[list[MeetingRoomBookingOut]])
async def get_bookings_query(
    department_name: str | None = Query(default=None),
    borrower_name: str | None = Query(default=None),
    submitted_from: str | None = Query(default=None, description="提交时间起（ISO 或本地时间）"),
    submitted_to: str | None = Query(default=None, description="提交时间止（上界，不含）"),
    booking_from: str | None = Query(default=None, description="借用时段与 [from,to) 有交集的起"),
    booking_to: str | None = Query(default=None, description="借用时段与 [from,to) 有交集的止（不含）"),
    room_id: int | None = Query(default=None, ge=1, le=4),
    include_cancelled: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[MeetingRoomBookingOut]]:
    try:
        sf, st = _opt_dt(submitted_from), _opt_dt(submitted_to)
        bf, bt = _opt_dt(booking_from), _opt_dt(booking_to)
        rows = await list_bookings_query(
            db,
            department_name=department_name,
            borrower_name=borrower_name,
            submitted_from=sf,
            submitted_to=st,
            booking_from=bf,
            booking_to=bt,
            room_id=room_id,
            include_cancelled=include_cancelled,
            limit=limit,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ApiResponse(success=True, message="ok", data=rows)


@router.get("/day-schedule", response_model=ApiResponse[list[MeetingRoomDayScheduleItemOut]])
async def get_day_schedule(
    day: str = Query(..., min_length=10, max_length=10, description="YYYY-MM-DD"),
    room_id: int = Query(..., ge=1, le=4),
    include_cancelled: bool = Query(default=False, description="甘特图是否包含已取消（默认仅有效预约）"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[MeetingRoomDayScheduleItemOut]]:
    try:
        rows = await day_schedule(db, day=day, room_id=room_id, include_cancelled=include_cancelled)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ApiResponse(success=True, message="ok", data=rows)


@router.post("/{booking_id}/cancel", response_model=ApiResponse[MeetingRoomBookingOut])
async def post_cancel(
    booking_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[MeetingRoomBookingOut]:
    try:
        data = await cancel_booking(db, booking_id=booking_id, current_user=current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return ApiResponse(success=True, message="ok", data=data)

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.seat_assignment import SeatAssignment
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.seat_assignment import SeatAssignBody, SeatAssignResult


router = APIRouter(prefix="/seat-assignments", tags=["Seat map / 工位"])

_seat_assign_editor = require_roles("office_admin", "system_admin")


@router.get("", response_model=ApiResponse[dict[str, str]])
async def list_seat_assignments(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[dict[str, str]]:
    result = await db.execute(select(SeatAssignment))
    rows = result.scalars().all()
    data = {row.seat_slot_key: row.ding_userid for row in rows}
    return ApiResponse(success=True, message="ok", data=data)


@router.put("/{seat_slot_key}", response_model=ApiResponse[SeatAssignResult | None])
async def put_seat_assignment(
    seat_slot_key: str,
    body: SeatAssignBody,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_seat_assign_editor),
) -> ApiResponse[SeatAssignResult | None]:
    key = seat_slot_key.strip()
    ding = body.ding_userid.strip()
    if not key:
        return ApiResponse(success=False, message="工位标识无效", data=None)
    if not ding:
        return ApiResponse(success=False, message="ding_userid 不能为空", data=None)

    ures = await db.execute(select(User).where(User.ding_userid == ding))
    target_user = ures.scalar_one_or_none()
    if not target_user:
        return ApiResponse(
            success=False,
            message="users 表中未找到该 ding_userid，请检查后重新输入",
            data=None,
        )

    res = await db.execute(select(SeatAssignment).where(SeatAssignment.seat_slot_key == key))
    row = res.scalar_one_or_none()
    if row:
        row.ding_userid = ding
    else:
        db.add(SeatAssignment(seat_slot_key=key, ding_userid=ding))
    await db.commit()

    return ApiResponse(
        success=True,
        message="ok",
        data=SeatAssignResult(seat_slot_key=key, ding_userid=ding),
    )


@router.delete("/{seat_slot_key}", response_model=ApiResponse[dict[str, str]])
async def delete_seat_assignment(
    seat_slot_key: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_seat_assign_editor),
) -> ApiResponse[dict[str, str]]:
    key = seat_slot_key.strip()
    if not key:
        return ApiResponse(success=False, message="工位标识无效", data={})

    res = await db.execute(select(SeatAssignment).where(SeatAssignment.seat_slot_key == key))
    row = res.scalar_one_or_none()
    if not row:
        return ApiResponse(success=True, message="ok", data={"removed": key})

    await db.delete(row)
    await db.commit()
    return ApiResponse(success=True, message="ok", data={"removed": key})

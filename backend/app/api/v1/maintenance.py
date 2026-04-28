from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.maintenance import (
    MaintenanceNotifyAddIn,
    MaintenanceNotifyLookupOut,
    MaintenanceNotifyRecipientOut,
    MaintenanceOverdueNotifyTargetOut,
    MaintenanceOverdueNotifyTargetSetIn,
    MaintenanceSeatOverlayItem,
    MaintenanceTicketComplete,
    MaintenanceTicketCreate,
    MaintenanceTicketOut,
    MaintenanceTicketRate,
)
from app.services.maintenance_notify_service import (
    add_notify_extras,
    get_overdue_notify_target_detail,
    get_user_by_ding_userid,
    list_notify_recipient_details,
    remove_notify_extra,
    set_overdue_notify_target,
)
from app.services.maintenance_ticket_service import (
    complete_ticket,
    create_ticket,
    get_ticket,
    list_all_tickets,
    list_my_tickets,
    list_seat_overlay,
    rate_ticket,
)
from app.services.role_service import user_has_any_role

router = APIRouter(prefix="/maintenance", tags=["Maintenance / 维修"])

_maintenance_notify_admin = require_roles("office_admin", "system_admin")


class MaintenanceListChannel(str, Enum):
    it = "it"
    daily = "daily"


@router.post("/tickets", response_model=ApiResponse[MaintenanceTicketOut])
async def api_create_ticket(
    payload: MaintenanceTicketCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[MaintenanceTicketOut]:
    try:
        data = await create_ticket(db, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/tickets/mine", response_model=ApiResponse[list[MaintenanceTicketOut]])
async def api_list_my_tickets(
    channel: MaintenanceListChannel = Query(MaintenanceListChannel.it, description="it=IT 报修，daily=日常维修"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[MaintenanceTicketOut]]:
    data = await list_my_tickets(db, current_user.id, channel.value)
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/tickets/seat-overlay", response_model=ApiResponse[list[MaintenanceSeatOverlayItem]])
async def api_list_seat_overlay(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[MaintenanceSeatOverlayItem]]:
    """已登录用户均可拉取：用于首页电子卡位图「待维修」工位态（不含已评价结案）。"""
    data = await list_seat_overlay(db)
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/tickets/all", response_model=ApiResponse[list[MaintenanceTicketOut]])
async def api_list_all_tickets(
    channel: MaintenanceListChannel = Query(MaintenanceListChannel.it, description="it=IT 报修，daily=日常维修"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[list[MaintenanceTicketOut]]:
    data = await list_all_tickets(db, channel.value)
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/tickets/{ticket_id}", response_model=ApiResponse[MaintenanceTicketOut])
async def api_get_ticket(
    ticket_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[MaintenanceTicketOut]:
    row = await get_ticket(db, ticket_id)
    if row is None:
        raise HTTPException(status_code=404, detail="工单不存在")

    is_admin = await user_has_any_role(db, current_user.id, ["office_admin", "system_admin"])
    if not is_admin and row.applicant_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权查看该工单")
    return ApiResponse(success=True, message="ok", data=MaintenanceTicketOut.model_validate(row))


@router.patch("/tickets/{ticket_id}/complete", response_model=ApiResponse[MaintenanceTicketOut])
async def api_complete_ticket(
    ticket_id: int,
    payload: MaintenanceTicketComplete,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[MaintenanceTicketOut]:
    try:
        data = await complete_ticket(db, ticket_id, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.patch("/tickets/{ticket_id}/rate", response_model=ApiResponse[MaintenanceTicketOut])
async def api_rate_ticket(
    ticket_id: int,
    payload: MaintenanceTicketRate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[MaintenanceTicketOut]:
    try:
        data = await rate_ticket(db, ticket_id, payload, current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=data)


@router.get(
    "/notify-recipients/lookup",
    response_model=ApiResponse[MaintenanceNotifyLookupOut],
)
async def lookup_maintenance_notify_recipient(
    ding_userid: str = Query(..., min_length=1),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[MaintenanceNotifyLookupOut]:
    u = await get_user_by_ding_userid(db, ding_userid)
    if u is None:
        raise HTTPException(status_code=404, detail="未找到该钉钉用户（请确认已同步到系统）")
    return ApiResponse(
        success=True,
        message="ok",
        data=MaintenanceNotifyLookupOut(
            ding_userid=u.ding_userid,
            name=u.name,
            department_name=u.department_name,
            position=u.position,
        ),
    )


@router.get("/notify-recipients", response_model=ApiResponse[list[MaintenanceNotifyRecipientOut]])
async def list_maintenance_notify_recipients(
    channel: MaintenanceListChannel = Query(MaintenanceListChannel.it, description="it=IT 报修，daily=日常维修"),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[list[MaintenanceNotifyRecipientOut]]:
    rows = await list_notify_recipient_details(db, channel.value)
    return ApiResponse(
        success=True,
        message="ok",
        data=[MaintenanceNotifyRecipientOut.model_validate(r) for r in rows],
    )


@router.post("/notify-recipients", response_model=ApiResponse[dict])
async def add_maintenance_notify_recipients(
    payload: MaintenanceNotifyAddIn,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[dict]:
    try:
        n = await add_notify_extras(db, payload.ding_userids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={"added": n})


@router.delete("/notify-recipients/{ding_userid}", response_model=ApiResponse[dict])
async def delete_maintenance_notify_recipient(
    ding_userid: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[dict]:
    try:
        await remove_notify_extra(db, ding_userid)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data={})


@router.get("/overdue-notify-target", response_model=ApiResponse[MaintenanceOverdueNotifyTargetOut])
async def get_maintenance_overdue_notify_target(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[MaintenanceOverdueNotifyTargetOut]:
    data = await get_overdue_notify_target_detail(db)
    return ApiResponse(success=True, message="ok", data=MaintenanceOverdueNotifyTargetOut.model_validate(data))


@router.put("/overdue-notify-target", response_model=ApiResponse[MaintenanceOverdueNotifyTargetOut])
async def set_maintenance_overdue_notify_target(
    payload: MaintenanceOverdueNotifyTargetSetIn,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_maintenance_notify_admin),
) -> ApiResponse[MaintenanceOverdueNotifyTargetOut]:
    try:
        data = await set_overdue_notify_target(
            db,
            payload.ding_userid,
            payload.threshold_minutes,
            payload.poll_interval_minutes,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return ApiResponse(success=True, message="ok", data=MaintenanceOverdueNotifyTargetOut.model_validate(data))

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.system_message import SystemMessageOut
from app.services.message_service import delete_low_stock_messages_for_item, list_messages_for_user, mark_message_as_read
from app.services.office_inventory_service import list_current_stock


router = APIRouter(prefix="/messages", tags=["Messages"])


@router.get("/me", response_model=ApiResponse[list[SystemMessageOut]])
async def get_my_messages(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[list[SystemMessageOut]]:
    stock_list = await list_current_stock(db)
    replenished_item_ids = [s.item_id for s in stock_list if not s.needs_restock]
    for item_id in replenished_item_ids:
        await delete_low_stock_messages_for_item(db, item_id)
    return ApiResponse(success=True, message="ok", data=await list_messages_for_user(db, current_user.id))


@router.post("/{message_id}/read", response_model=ApiResponse[SystemMessageOut])
async def read_message(
    message_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ApiResponse[SystemMessageOut]:
    message = await mark_message_as_read(db, message_id, current_user.id)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return ApiResponse(success=True, message="ok", data=message)

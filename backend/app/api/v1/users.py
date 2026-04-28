from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.user import UserOut
from app.services.role_service import get_user_role_codes


router = APIRouter(prefix="/users", tags=["Users"])


async def _normalize_user_out(db: AsyncSession, user: User) -> UserOut:
    out = UserOut.model_validate(user)
    out.roles = []  # exclude from_attributes
    dept_name = out.department_name or ""
    out.department_names = [dept_name] if dept_name else []
    out.department_name = dept_name
    if not out.department_full_name:
        out.department_full_name = dept_name or None
    out.roles = await get_user_role_codes(db, user.id)
    return out


@router.get("/me", response_model=ApiResponse[UserOut])
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[UserOut]:
    """
    返回当前登录用户的钉钉信息快照。
    字段包括：name、mobile、department_name、position、ding_userid、roles 等。
    """
    return ApiResponse(success=True, message="ok", data=await _normalize_user_out(db, current_user))


@router.get("/seat-map-profiles", response_model=ApiResponse[list[UserOut]])
async def get_seat_map_profiles(
    limit: int = Query(default=8, ge=1, le=24),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[UserOut]]:
    stmt = (
        select(User)
        .where(User.name.is_not(None))
        .order_by(func.random())
        .limit(limit)
    )
    result = await db.execute(stmt)
    users = result.scalars().all()
    return ApiResponse(success=True, message="ok", data=[await _normalize_user_out(db, user) for user in users])


@router.get("/by-names", response_model=ApiResponse[list[UserOut]])
async def get_users_by_names(
    names: list[str] = Query(default=[]),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[UserOut]]:
    """按姓名精确匹配；同一姓名多人时全部返回（用于工位绑定重名选择）。"""
    cleaned_names = list(dict.fromkeys(name.strip() for name in names if name and name.strip()))
    if not cleaned_names:
        return ApiResponse(success=True, message="ok", data=[])

    stmt = (
        select(User)
        .where(User.name.in_(cleaned_names))
        .order_by(User.name.asc(), User.id.asc())
    )
    result = await db.execute(stmt)
    users = result.scalars().all()
    data = [await _normalize_user_out(db, user) for user in users]
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/by-ding-userids", response_model=ApiResponse[list[UserOut]])
async def get_users_by_ding_userids(
    ding_userids: list[str] = Query(default=[]),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[UserOut]]:
    cleaned_ids = [item.strip() for item in ding_userids if item and item.strip()]
    if not cleaned_ids:
        return ApiResponse(success=True, message="ok", data=[])

    stmt = select(User).where(User.ding_userid.in_(cleaned_ids))
    result = await db.execute(stmt)
    users = result.scalars().all()
    user_map = {user.ding_userid: user for user in users if user.ding_userid}
    ordered = [await _normalize_user_out(db, user_map[item]) for item in cleaned_ids if item in user_map]
    return ApiResponse(success=True, message="ok", data=ordered)


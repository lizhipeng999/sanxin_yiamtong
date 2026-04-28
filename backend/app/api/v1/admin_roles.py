from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.rbac import RoleOut, UserRoleAssignmentRequest, UserRoleUserOut
from app.services.role_service import (
    assign_role_to_user,
    list_roles,
    list_users_with_roles,
    remove_role_from_user,
    remove_roles_from_user_if_exist,
)


router = APIRouter(prefix="/admin/roles", tags=["Admin Roles"])
settings = get_settings()


@router.get("/users", response_model=ApiResponse[list[UserRoleUserOut]])
async def get_role_users(
    _: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[list[UserRoleUserOut]]:
    return ApiResponse(success=True, message="ok", data=await list_users_with_roles(db))


@router.get("", response_model=ApiResponse[list[RoleOut]])
async def get_roles(
    _: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[list[RoleOut]]:
    return ApiResponse(success=True, message="ok", data=await list_roles(db))


@router.post("/assign", response_model=ApiResponse[dict])
async def assign_user_role(
    payload: UserRoleAssignmentRequest,
    _: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await assign_role_to_user(db, payload.user_id, payload.role_code)
    return ApiResponse(success=True, message="ok", data={"assigned": True})


@router.post("/remove", response_model=ApiResponse[dict])
async def remove_user_role(
    payload: UserRoleAssignmentRequest,
    _: User = Depends(require_roles("system_admin")),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    await remove_role_from_user(db, payload.user_id, payload.role_code)
    return ApiResponse(success=True, message="ok", data={"removed": True})


@router.post("/bootstrap-me", response_model=ApiResponse[dict])
async def bootstrap_my_roles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    if settings.environment != "development":
        return ApiResponse(success=False, message="仅 development 可用", data=None)
    await assign_role_to_user(db, current_user.id, "system_admin")
    await assign_role_to_user(db, current_user.id, "office_admin")
    return ApiResponse(
        success=True,
        message="ok",
        data={"user_id": current_user.id, "granted_roles": ["system_admin", "office_admin"]},
    )


@router.post("/revoke-me", response_model=ApiResponse[dict])
async def revoke_my_roles(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[dict]:
    """解除当前账号的临时赋权（仅 development 可用）。"""
    if settings.environment != "development":
        return ApiResponse(success=False, message="仅 development 可用", data=None)
    revoked = await remove_roles_from_user_if_exist(
        db, current_user.id, ["system_admin", "office_admin"]
    )
    return ApiResponse(
        success=True,
        message="ok",
        data={"user_id": current_user.id, "revoked_roles": revoked},
    )

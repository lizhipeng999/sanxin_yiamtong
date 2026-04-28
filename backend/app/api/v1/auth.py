import logging

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import create_access_token
from app.core.ding_client import (
    get_userid_by_code,
)
from app.schemas.common import ApiResponse
from app.schemas.user import UserOut
from app.services.role_service import get_user_role_codes
from app.services.user_service import get_or_create_user_by_username, get_user_by_ding_userid
from app.core.config import get_settings


router = APIRouter(prefix="/auth", tags=["Auth"])
logger = logging.getLogger(__name__)


class DingTalkLoginRequest(BaseModel):
    authCode: str


class TokenResponse(BaseModel):
    token: str
    user: UserOut


class DevLoginRequest(BaseModel):
    username: str


@router.post("/dingtalk/login", response_model=ApiResponse[TokenResponse])
async def dingtalk_login(
    payload: DingTalkLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    """钉钉登录：只做身份校验 + 读取本地 users 表，不覆盖数据库。"""
    auth_code = payload.authCode.strip()
    logger.info("DingTalk login request received, authCode_present=%s", bool(auth_code))

    if not auth_code:
        logger.warning("DingTalk login failed: empty authCode")
        raise ValueError("authCode is empty")

    try:
        # 只用 authCode 换取 userid（不取详情，不写库）
        userid = await get_userid_by_code(auth_code)
        logger.info("DingTalk userid acquired: %s", userid)

        user = await get_user_by_ding_userid(db, ding_userid=userid)
        if user is None:
            return ApiResponse(
                success=False,
                message="请联系研发所新增权限",
                data=None,
            )

        token = create_access_token(subject=user.id)
        user_out = UserOut.model_validate(user)
        # 与 /users/me 一致，保证 department_full_name 有值时优先展示全称
        dept_name = user_out.department_name or ""
        user_out.department_names = [dept_name] if dept_name else []
        if not user_out.department_full_name:
            user_out.department_full_name = dept_name or None
        user_out.roles = await get_user_role_codes(db, user.id)

        return ApiResponse(success=True, message="ok", data=TokenResponse(token=token, user=user_out))
    except Exception as exc:
        logger.exception("DingTalk login error: %s", exc)
        return ApiResponse(success=False, message=str(exc), data=None)


@router.post("/dev-login", response_model=ApiResponse[TokenResponse])
async def dev_login(
    payload: DevLoginRequest,
    db: AsyncSession = Depends(get_db),
) -> ApiResponse[TokenResponse]:
    """
    开发环境专用登录：
    - 根据 username 查询 users 表
    - 不存在则自动创建一个测试用户
    - 返回 JWT 和用户信息
    """
    settings = get_settings()
    if not settings.allow_dev_login:
        raise HTTPException(status_code=403, detail="开发登录已关闭，请使用钉钉登录")

    username = payload.username.strip()
    if not username:
        raise ValueError("username is empty")

    user = await get_or_create_user_by_username(db, username=username)
    token = create_access_token(subject=user.id)
    logger.info("Dev login success, username=%s, user_id=%s", username, user.id)
    user_out = UserOut.model_validate(user)
    user_out.roles = await get_user_role_codes(db, user.id)
    return ApiResponse(
        success=True,
        message="ok",
        data=TokenResponse(token=token, user=user_out),
    )


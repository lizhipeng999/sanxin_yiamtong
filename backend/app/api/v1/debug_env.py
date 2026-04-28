# 独立文件，仅注册 env-keys / env-preview，避免与 debug 主路由冲突或导入顺序问题
from fastapi import APIRouter

from app.schemas.common import ApiResponse

router = APIRouter(prefix="/api/v1/debug", tags=["Debug"])


@router.get("/env-keys", response_model=ApiResponse[dict], include_in_schema=True)
async def debug_env_keys():
    from app.core.config import get_env_keys_debug
    data = get_env_keys_debug()
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/env-preview", response_model=ApiResponse[dict], include_in_schema=True)
async def debug_env_preview():
    from app.core.config import get_env_preview
    data = get_env_preview()
    return ApiResponse(success=True, message="ok", data=data)

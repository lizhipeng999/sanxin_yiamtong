from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.core.ding_client import LAST_DINGTALK_DEBUG
from app.schemas.common import ApiResponse
from app.services.sync_service import get_sync_progress, start_sync_task

# prefix 仅 "/debug"，在 main 里用 prefix=api_prefix 拼成 /api/v1/debug
router = APIRouter(prefix="/debug", tags=["Debug"])


@router.get("/dingtalk-config", response_model=ApiResponse[dict])
async def get_dingtalk_config() -> ApiResponse[dict]:
    """不返回真实 secret，只返回是否已配置。"""
    settings = get_settings()
    data = {
        "has_app_key": bool(settings.dingtalk_app_key and str(settings.dingtalk_app_key).strip()),
        "has_app_secret": bool(settings.dingtalk_app_secret and str(settings.dingtalk_app_secret).strip()),
        "base_url": settings.api_v1_prefix,
        "environment": settings.environment,
    }
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/env-keys", response_model=ApiResponse[dict])
async def debug_env_keys():
    """cwd、env_file、os 与 settings 三键是否非空。"""
    from app.core.config import get_env_keys_debug
    data = get_env_keys_debug()
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/env-preview", response_model=ApiResponse[dict])
async def debug_env_preview():
    """仅前3位+长度，不返回完整 secret。"""
    from app.core.config import get_env_preview
    data = get_env_preview()
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/openapi-check", response_model=ApiResponse[dict], include_in_schema=False)
async def openapi_check() -> ApiResponse[dict]:
    """运行时检查：OpenAPI 中包含的 debug 路径。"""
    try:
        from app.main import app
        paths = [p for p in app.openapi().get("paths", {}) if "debug" in p]
        return ApiResponse(success=True, message="ok", data={"debug_paths_in_openapi": sorted(paths)})
    except Exception as e:
        return ApiResponse(success=False, message=str(e), data={"type": type(e).__name__})


@router.get("/dingtalk-last-detail", response_model=ApiResponse[dict])
async def dingtalk_last_detail() -> ApiResponse[dict]:
    """
    最近一次钉钉登录的调试信息：仅在 development 环境使用。
    data: { user_detail_raw, department_detail_raw, mapped_result }
    """
    settings = get_settings()
    if settings.environment != "development":
        # 非开发环境直接返回 404 语义
        return ApiResponse(success=False, message="Not available in this environment", data={})

    data = {
        "user_detail_raw": LAST_DINGTALK_DEBUG.get("user_detail_raw"),
        "department_detail_raw": LAST_DINGTALK_DEBUG.get("department_detail_raw"),
        "mapped_result": LAST_DINGTALK_DEBUG.get("mapped_result"),
    }
    return ApiResponse(success=True, message="ok", data=data)


@router.get("/current-dingtalk-user-full", response_model=ApiResponse[dict])
async def current_dingtalk_user_full() -> ApiResponse[dict]:
    """
    当前登录用户的完整聚合结果，仅在 development 环境启用。
    返回：mapped_result / user_detail_raw / department_details_raw
    """
    settings = get_settings()
    if settings.environment != "development":
        raise HTTPException(status_code=404, detail="Not Found")

    full = LAST_DINGTALK_DEBUG.get("current_user_full") or {}
    data = {
        "mapped_result": full.get("mapped_result") or {},
        "user_detail_raw": LAST_DINGTALK_DEBUG.get("user_detail_raw"),
        "department_details_raw": LAST_DINGTALK_DEBUG.get("department_details_raw") or [],
    }
    return ApiResponse(success=True, message="ok", data=data)


@router.post("/sync-dingtalk-users", response_model=ApiResponse[dict])
async def sync_dingtalk_users(
) -> ApiResponse[dict]:
    settings = get_settings()
    if settings.environment != "development":
        raise HTTPException(status_code=404, detail="Not Found")

    started = start_sync_task()
    return ApiResponse(success=True, message="ok", data={"started": started})


@router.get("/sync-progress", response_model=ApiResponse[dict])
async def sync_progress() -> ApiResponse[dict]:
    settings = get_settings()
    if settings.environment != "development":
        raise HTTPException(status_code=404, detail="Not Found")
    return ApiResponse(success=True, message="ok", data=get_sync_progress())


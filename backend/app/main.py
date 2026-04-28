import logging
import os
import sys
import asyncio
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from starlette.routing import Mount, Route

from app.api.v1 import (
    admin_roles,
    auth,
    debug,
    health,
    maintenance,
    meeting_room_bookings,
    messages,
    fire_equipments,
    office_batch_outbounds,
    office_issues,
    office_items,
    office_purchases,
    office_reports,
    seat_assignments,
    uniform,
    users,
)
from app.core.config import get_settings, log_config_loading
from app.db.session import AsyncSessionLocal, init_db
from app.schemas.common import ApiResponse

# 启动时立即打印，确认 worker 进程加载的是本文件（uvicorn --reload 子进程）
print("[MAIN] Loading app.main from:", Path(__file__).resolve(), file=sys.stderr, flush=True)

logger = logging.getLogger(__name__)
settings = get_settings()
_maintenance_overdue_task: asyncio.Task | None = None

# 用于诊断：确认运行的是当前代码库（backend 绝对路径）
_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _collect_paths(routes, prefix: str = ""):
    """递归收集所有路由路径（处理 Mount），保证返回字符串列表。"""
    out = []
    for r in routes:
        if isinstance(r, Mount):
            out.extend(_collect_paths(r.routes, prefix + str(getattr(r, "path", ""))))
        elif isinstance(r, Route):
            out.append(prefix + str(getattr(r, "path", "")))
    return out


def create_app() -> FastAPI:
    print("[MAIN] create_app() called", file=sys.stderr, flush=True)
    log_config_loading()

    app = FastAPI(title=settings.app_name)

    # 纯文本探针：若非本仓库后端或 8001 被其它程序占用，此地址也会 404
    @app.get("/who-am-i-backend", response_class=PlainTextResponse, include_in_schema=True)
    async def who_am_i_backend() -> str:
        return (
            "admin_one_code_backend\n"
            f"main_py={Path(__file__).resolve()}\n"
            f"backend_dir={_BACKEND_DIR}\n"
            f"api_v1_prefix={settings.api_v1_prefix}\n"
        )

    # 根路径诊断，与 /health 相同用 ApiResponse 返回，避免 invalid response
    @app.get("/diag-routes", response_model=ApiResponse[dict], include_in_schema=False)
    async def diag_routes() -> ApiResponse[dict]:
        try:
            paths = _collect_paths(app.routes)
            data = {
                "backend_dir": str(_BACKEND_DIR),
                "cwd": os.getcwd(),
                "routes_count": len(paths),
                "routes": sorted(str(p) for p in paths),
                "debug_routes": sorted(str(p) for p in paths if "debug" in str(p)),
            }
            return ApiResponse(success=True, message="ok", data=data)
        except Exception as e:
            return ApiResponse(success=False, message=str(e), data={"type": type(e).__name__})

    print("[MAIN] registered /diag-routes", file=sys.stderr, flush=True)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=ApiResponse[dict])
    async def root_health(routes: bool = False) -> ApiResponse[dict]:
        """GET /health 正常；加 ?routes=1 可返回当前注册的路由列表（用于排查 diag/debug 路径被拦）。"""
        if not routes:
            return ApiResponse(success=True, message="ok", data={"status": "ok"})
        paths = _collect_paths(app.routes)
        return ApiResponse(
            success=True,
            message="ok",
            data={
                "backend_dir": str(_BACKEND_DIR),
                "routes_count": len(paths),
                "routes": sorted(str(p) for p in paths),
                "debug_routes": sorted(str(p) for p in paths if "debug" in str(p)),
            },
        )

    api_prefix = settings.api_v1_prefix

    # 与 /health 同风格，但路径不含 diag/debug，便于排查是否被拦截
    @app.get(api_prefix + "/routes", response_model=ApiResponse[dict], include_in_schema=False)
    async def api_routes() -> ApiResponse[dict]:
        paths = _collect_paths(app.routes)
        return ApiResponse(
            success=True,
            message="ok",
            data={
                "backend_dir": str(_BACKEND_DIR),
                "routes_count": len(paths),
                "routes": sorted(str(p) for p in paths),
                "debug_routes": sorted(str(p) for p in paths if "debug" in str(p)),
            },
        )

    app.include_router(health.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(users.router, prefix=api_prefix)
    app.include_router(seat_assignments.router, prefix=api_prefix)
    app.include_router(meeting_room_bookings.router, prefix=api_prefix)
    app.include_router(debug.router, prefix=api_prefix)
    app.include_router(admin_roles.router, prefix=api_prefix)
    app.include_router(messages.router, prefix=api_prefix)
    app.include_router(office_items.router, prefix=api_prefix)
    app.include_router(office_purchases.router, prefix=api_prefix)
    app.include_router(office_issues.router, prefix=api_prefix)
    app.include_router(office_batch_outbounds.router, prefix=api_prefix)
    app.include_router(office_reports.router, prefix=api_prefix)
    app.include_router(maintenance.router, prefix=api_prefix)
    app.include_router(uniform.router, prefix=api_prefix)
    app.include_router(fire_equipments.router, prefix=api_prefix)

    # 固定字面路径：即使 API_V1_PREFIX 曾被误配，仍可区分「是否为本仓库后端」
    @app.get(
        "/api/v1/uniform/__alive__",
        response_model=ApiResponse[dict],
        tags=["Uniform / 工衣"],
        summary="探活（路径写死为 /api/v1/...，用于排查前缀配置与其它进程占用 8001）",
    )
    async def uniform___alive__() -> ApiResponse[dict]:
        return ApiResponse(
            success=True,
            message="ok",
            data={"module": "uniform", "via": "main_literal_path", "api_v1_prefix": api_prefix},
        )

    @app.get(
        api_prefix + "/diagnostics/build",
        response_model=ApiResponse[dict],
        tags=["Diagnostics"],
        summary="运行中后端是否含工衣等路由（排查多目录/旧进程）",
    )
    async def build_diagnostics() -> ApiResponse[dict]:
        paths = _collect_paths(app.routes)
        uni = [str(p) for p in paths if "uniform" in str(p).lower()]
        return ApiResponse(
            success=True,
            message="ok",
            data={
                "backend_dir": str(_BACKEND_DIR),
                "main_file": str(Path(__file__).resolve()),
                "cwd": os.getcwd(),
                "api_v1_prefix": api_prefix,
                "uniform_route_count": len(uni),
                "uniform_paths": sorted(uni),
                "routes_total": len(paths),
            },
        )

    _paths_check = _collect_paths(app.routes)
    _uniform_paths = [str(p) for p in _paths_check if "uniform" in str(p).lower()]
    if len(_uniform_paths) < 1:
        raise RuntimeError(
            "工衣路由未注册：当前 app 路径中未包含 uniform。"
            "请确认在「智慧行政一码通\\backend」目录执行 uvicorn，且磁盘上的 app/main.py 已包含 include_router(uniform.router)。"
        )

    @app.on_event("startup")
    async def on_startup() -> None:
        global _maintenance_overdue_task
        await init_db()
        try:
            from app.services.office_inventory_service import sync_low_stock_messages
            from app.services.office_warning_service import check_department_month_avg_warnings
            from app.services.ding_repair_notify import notify_repair_ticket_overdue_3d

            async with AsyncSessionLocal() as db:
                await sync_low_stock_messages(db)
                await check_department_month_avg_warnings(db, stat_month=None, threshold_amount=30.0)
                await notify_repair_ticket_overdue_3d(db)
        except Exception as exc:
            logger.warning("Startup sync office messages failed (non-fatal): %s", exc)

        async def _maintenance_overdue_loop() -> None:
            from app.services.ding_repair_notify import notify_repair_ticket_overdue_3d
            from app.services.maintenance_notify_service import get_overdue_notify_poll_interval_seconds

            while True:
                sleep_seconds = 300
                try:
                    async with AsyncSessionLocal() as db:
                        await notify_repair_ticket_overdue_3d(db)
                        sleep_seconds = await get_overdue_notify_poll_interval_seconds(db)
                except Exception as exc:
                    logger.warning("Periodic overdue maintenance notify failed (non-fatal): %s", exc)
                await asyncio.sleep(max(60, int(sleep_seconds)))

        _maintenance_overdue_task = asyncio.create_task(_maintenance_overdue_loop(), name="maintenance-overdue-3d-notify")

        paths = _collect_paths(app.routes)
        print("[MAIN] Startup: routes=%s" % len(paths), sorted(paths), file=sys.stderr, flush=True)
        logger.info("Backend dir: %s", _BACKEND_DIR)
        logger.info("Registered routes (%s): %s", len(paths), sorted(paths))

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        global _maintenance_overdue_task
        t = _maintenance_overdue_task
        _maintenance_overdue_task = None
        if t is None:
            return
        t.cancel()
        try:
            await t
        except asyncio.CancelledError:
            pass

    return app


app = create_app()
print("[MAIN] app created, routes count:", len(app.routes), file=sys.stderr, flush=True)

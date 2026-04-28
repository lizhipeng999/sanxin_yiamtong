import asyncio
import logging
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

from app.core.ding_client import get_user_detail, list_sub_dept_ids, list_users_in_dept
from app.db.session import AsyncSessionLocal
from app.services.user_service import upsert_user_from_dingtalk


logger = logging.getLogger(__name__)


@dataclass
class SyncProgress:
    running: bool = False
    started_at: float = 0.0
    finished_at: float = 0.0
    departments_total: int = 0
    departments_done: int = 0
    users_seen: int = 0
    users_done: int = 0
    users_failed: int = 0
    last_user_name: str = ""
    last_userid: str = ""
    last_error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.started_at:
            d["elapsed_seconds"] = round((time.time() - self.started_at), 2)
        else:
            d["elapsed_seconds"] = 0
        return d


SYNC_PROGRESS = SyncProgress()
_SYNC_TASK: Optional[asyncio.Task] = None


async def _retry(coro_factory, retries: int = 3, base_sleep: float = 0.5):
    last_exc: Exception | None = None
    for i in range(retries):
        try:
            return await coro_factory()
        except Exception as exc:
            last_exc = exc
            await asyncio.sleep(base_sleep * (2**i))
    assert last_exc is not None
    raise last_exc


async def _sync_one_user(userid: str, dept_id_hint: str | None = None) -> None:
    detail = await get_user_detail(userid)

    # 部门信息：优先使用 detail 里解析出的 department_id_first / department_name
    department_id = detail.get("department_id_first") or dept_id_hint
    department_name = detail.get("department_full_name") or detail.get("department_name")

    # 每个用户独立 DB session，避免并发/生命周期问题
    async with AsyncSessionLocal() as db:
        user = await upsert_user_from_dingtalk(
            db,
            ding_userid=userid,
            name=detail.get("name"),
            mobile=detail.get("mobile") or "",
            avatar=detail.get("avatar") or detail.get("avatar_url") or "",
            department_id=str(department_id) if department_id else None,
            department_name=str(department_name) if department_name else None,
            position=detail.get("title") or detail.get("position") or "",
        )

    # 每跑一个打印一个人名（不打印手机号明文）
    print(f"[SYNC] user={user.name} userid={userid} dept={user.department_name}", flush=True)


async def sync_all_active_users(_db_unused=None, concurrency: int = 3) -> None:
    global _SYNC_TASK
    if SYNC_PROGRESS.running:
        return

    SYNC_PROGRESS.running = True
    SYNC_PROGRESS.started_at = time.time()
    SYNC_PROGRESS.finished_at = 0.0
    SYNC_PROGRESS.departments_done = 0
    SYNC_PROGRESS.users_seen = 0
    SYNC_PROGRESS.users_done = 0
    SYNC_PROGRESS.users_failed = 0
    SYNC_PROGRESS.last_user_name = ""
    SYNC_PROGRESS.last_userid = ""
    SYNC_PROGRESS.last_error = ""

    seen_userids: set[str] = set()

    try:
        # 边遍历部门边同步，避免先全量拉部门导致长时间无进度
        stack: list[int] = [1]
        seen_depts: set[int] = set()
        SYNC_PROGRESS.departments_total = 0

        while stack:
            dept_id = stack.pop()
            if dept_id in seen_depts:
                continue
            seen_depts.add(dept_id)
            SYNC_PROGRESS.departments_total = len(seen_depts)

            # 先取子部门，保证即使当前部门用户列表失败也能继续推进
            try:
                SYNC_PROGRESS.last_error = f"listing sub-depts of {dept_id}"
                children = await _retry(lambda: list_sub_dept_ids(dept_id))
            except Exception as exc:
                children = []
                print(f"[SYNC] list_sub_dept_ids failed dept_id={dept_id} err={exc}", flush=True)
            for c in children:
                if int(c) not in seen_depts:
                    stack.append(int(c))

            # 再同步该部门的用户
            try:
                cursor = 0
                while True:
                    SYNC_PROGRESS.last_error = f"listing users in dept {dept_id}"
                    page = await _retry(lambda: list_users_in_dept(dept_id=dept_id, cursor=cursor, size=100))
                    items = page.get("list") or []
                    for it in items:
                        userid = it.get("userid") or it.get("userId")
                        name = it.get("name") or ""
                        if not userid:
                            continue
                        userid = str(userid)
                        if userid in seen_userids:
                            continue
                        seen_userids.add(userid)
                        SYNC_PROGRESS.users_seen += 1
                        SYNC_PROGRESS.last_user_name = str(name)
                        SYNC_PROGRESS.last_userid = userid
                        try:
                            SYNC_PROGRESS.last_error = f"syncing userid {userid}"
                            await _retry(lambda: _sync_one_user(userid, str(dept_id)))
                            SYNC_PROGRESS.users_done += 1
                        except Exception as exc:
                            SYNC_PROGRESS.users_failed += 1
                            SYNC_PROGRESS.last_error = str(exc)
                            print(f"[SYNC] failed userid={userid} err={exc}", flush=True)

                    if not page.get("has_more"):
                        break
                    cursor = int(page.get("next_cursor") or 0)
            except PermissionError as exc:
                SYNC_PROGRESS.last_error = str(exc)
                print(f"[SYNC] permission error, aborting: {exc}", flush=True)
                raise
            except Exception as exc:
                SYNC_PROGRESS.last_error = str(exc)
                print(f"[SYNC] list_users_in_dept failed dept_id={dept_id} err={exc}", flush=True)

            SYNC_PROGRESS.departments_done += 1

        SYNC_PROGRESS.last_error = ""
    except Exception as exc:
        SYNC_PROGRESS.last_error = str(exc)
        print(f"[SYNC] fatal err={exc}", flush=True)

    finally:
        SYNC_PROGRESS.running = False
        SYNC_PROGRESS.finished_at = time.time()
        _SYNC_TASK = None


def get_sync_progress() -> Dict[str, Any]:
    return SYNC_PROGRESS.to_dict()


def start_sync_task() -> bool:
    """
    启动后台同步任务。返回是否成功启动（已在运行则返回 False）。
    """
    global _SYNC_TASK
    if SYNC_PROGRESS.running or (_SYNC_TASK and not _SYNC_TASK.done()):
        return False
    _SYNC_TASK = asyncio.create_task(sync_all_active_users())
    return True


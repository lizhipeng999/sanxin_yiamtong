from typing import Any, Dict, List
import time
import asyncio
import json

import httpx
import logging

from app.core.config import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()


BASE_URL = "https://oapi.dingtalk.com"

# 最近一次钉钉调用的调试缓存，仅用于开发环境排查
LAST_DINGTALK_DEBUG: Dict[str, Any] = {
    # 脱敏后的用户详情原始 JSON（来自 topapi/v2/user/get 的 result）
    "user_detail_raw": None,
    # 部门详情原始 JSON 数组（来自 topapi/v2/department/get 的返回集合）
    "department_details_raw": [],
    # 登录流程整理出的当前用户聚合结果（mapped_result）
    "current_user_full": None,
}

_TOKEN_LOCK = asyncio.Lock()
_TOKEN_CACHE: Dict[str, Any] = {"access_token": None, "expires_at": 0.0}

async def list_sub_dept_ids(parent_dept_id: int | str = 1) -> List[int]:
    """
    获取子部门 ID 列表（仅一层）。
    接口：topapi/v2/department/listsubid
    """
    access_token = await get_access_token()
    url = f"{BASE_URL}/topapi/v2/department/listsubid"
    params = {"access_token": access_token}
    payload = {"dept_id": int(parent_dept_id)}
    async with httpx.AsyncClient(trust_env=False) as client:
        resp = await client.post(url, params=params, json=payload, timeout=10.0)
    data: Dict[str, Any] = resp.json()
    if data.get("errcode") != 0:
        raise RuntimeError(f"DingTalk listsubid failed: {data}")
    result = data.get("result") or {}
    dept_id_list = result.get("dept_id_list") or []
    return [int(x) for x in dept_id_list]


async def get_all_dept_ids(root_dept_id: int = 1) -> List[int]:
    """
    从根部门开始递归获取所有部门 ID（包含根）。
    """
    all_ids: List[int] = []
    stack: List[int] = [root_dept_id]
    seen: set[int] = set()
    while stack:
        dept_id = stack.pop()
        if dept_id in seen:
            continue
        seen.add(dept_id)
        all_ids.append(dept_id)
        try:
            children = await list_sub_dept_ids(dept_id)
        except Exception as exc:
            logger.warning("list_sub_dept_ids failed for %s: %r", dept_id, exc)
            children = []
        for c in children:
            if c not in seen:
                stack.append(c)
    return all_ids


async def list_users_in_dept(
    dept_id: int,
    cursor: int = 0,
    size: int = 100,
) -> Dict[str, Any]:
    """
    分页获取部门下用户列表（含 userid 等）。
    接口：topapi/v2/user/list
    返回：{ has_more, next_cursor, list }
    """
    access_token = await get_access_token()
    url = f"{BASE_URL}/topapi/v2/user/list"
    params = {"access_token": access_token}
    payload = {"dept_id": int(dept_id), "cursor": cursor, "size": size, "order_field": "modify_desc"}
    async with httpx.AsyncClient(trust_env=False) as client:
        resp = await client.post(url, params=params, json=payload, timeout=10.0)
    data: Dict[str, Any] = resp.json()
    if data.get("errcode") != 0:
        # 常见：权限未开通 qyapi_get_department_member
        if data.get("errcode") == 88 and str(data.get("sub_code")) == "60011":
            raise PermissionError(f"DingTalk scope not granted: {data}")
        raise RuntimeError(f"DingTalk user list failed: {data}")
    result = data.get("result") or {}
    has_more = bool(result.get("has_more"))
    next_cursor = int(result.get("next_cursor") or 0)
    user_list = result.get("list") or []
    return {"has_more": has_more, "next_cursor": next_cursor, "list": user_list}


async def get_access_token() -> str:
    """
    使用 appKey + appSecret 获取钉钉 access_token。
    文档：GET https://oapi.dingtalk.com/gettoken
    """
    has_app_key = bool(settings.dingtalk_app_key)
    has_app_secret = bool(settings.dingtalk_app_secret)
    logger.info(
        "DingTalk config: has_app_key=%s, has_app_secret=%s",
        has_app_key,
        has_app_secret,
    )

    if not has_app_key or not has_app_secret:
        logger.error("DingTalk app key/secret not configured or empty")
        raise RuntimeError("DingTalk app key/secret not configured")

    # cache
    now = time.time()
    cached = _TOKEN_CACHE.get("access_token")
    expires_at = float(_TOKEN_CACHE.get("expires_at") or 0.0)
    if cached and now < (expires_at - 30):
        return str(cached)

    async with _TOKEN_LOCK:
        now = time.time()
        cached = _TOKEN_CACHE.get("access_token")
        expires_at = float(_TOKEN_CACHE.get("expires_at") or 0.0)
        if cached and now < (expires_at - 30):
            return str(cached)

        params = {
            "appkey": settings.dingtalk_app_key,
            "appsecret": settings.dingtalk_app_secret,
        }
        url = f"{BASE_URL}/gettoken"
        logger.info("Requesting DingTalk access_token: url=%s", url)

        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.get(url, params=params, timeout=10.0)
        data: Dict[str, Any] = resp.json()

    logger.info(
        "DingTalk gettoken response: errcode=%s, errmsg=%s",
        data.get("errcode"),
        data.get("errmsg"),
    )

    if data.get("errcode") != 0:
        raise RuntimeError(f"DingTalk gettoken failed: {data}")

    access_token = data.get("access_token")
    if not access_token:
        raise RuntimeError("DingTalk gettoken returned no access_token")

    expires_in = data.get("expires_in") or 7200
    try:
        expires_in = int(expires_in)
    except Exception:
        expires_in = 7200
    _TOKEN_CACHE["access_token"] = access_token
    _TOKEN_CACHE["expires_at"] = time.time() + expires_in
    return str(access_token)


async def send_work_notification_text(userids: list[str], content: str, *, agent_id: int) -> Dict[str, Any]:
    """
    发送企业内部应用工作通知（文本）。
    接口：POST https://oapi.dingtalk.com/topapi/message/corpconversation/asyncsend_v2
    要求：Body 为 application/x-www-form-urlencoded，且 msg 字段为 JSON 字符串。
    """
    uid_list = [str(u).strip() for u in (userids or []) if str(u).strip()]
    if not uid_list:
        raise ValueError("userids empty")
    if not content or not str(content).strip():
        raise ValueError("content empty")

    access_token = await get_access_token()
    url = f"{BASE_URL}/topapi/message/corpconversation/asyncsend_v2"
    params = {"access_token": access_token}
    msg_str = json.dumps(
        {"msgtype": "text", "text": {"content": str(content).strip()}},
        ensure_ascii=False,
    )
    form = {
        "agent_id": str(int(agent_id)),
        "userid_list": ",".join(uid_list),
        "msg": msg_str,
    }
    async with httpx.AsyncClient(trust_env=False) as client:
        resp = await client.post(url, params=params, data=form, timeout=15.0)
    data: Dict[str, Any] = resp.json()
    if data.get("errcode") != 0:
        raise RuntimeError(f"DingTalk asyncsend_v2 failed: {data}")
    return data


async def get_userid_by_code(auth_code: str) -> str:
    """
    使用 access_token + authCode 获取 userid。
    接口：topapi/v2/user/getuserinfo
    """
    if not auth_code:
        raise ValueError("authCode is empty")

    access_token = await get_access_token()
    logger.info("DingTalk access_token acquired for getuserinfo")

    url = f"{BASE_URL}/topapi/v2/user/getuserinfo"
    params = {"access_token": access_token}
    payload = {"code": auth_code}

    logger.info("Requesting DingTalk user by code, url=%s", url)

    async with httpx.AsyncClient(trust_env=False) as client:
        resp = await client.post(url, params=params, json=payload, timeout=5.0)
    data: Dict[str, Any] = resp.json()

    logger.info(
        "DingTalk getuserinfo response: errcode=%s, errmsg=%s, raw=%s",
        data.get("errcode"),
        data.get("errmsg"),
        data,
    )

    if data.get("errcode") != 0:
        raise RuntimeError(f"DingTalk getuserinfo failed: {data}")

    result = data.get("result") or {}
    userid = result.get("userid") or result.get("userId")
    if not userid:
        raise RuntimeError("DingTalk getuserinfo returned no userid")

    return userid


async def get_department_name(access_token: str, dept_id: str | None) -> str | None:
    """
    根据部门 ID 查询部门名称（单个）。
    使用 topapi/v2/department/get 接口；若失败则返回 None，不阻塞登录流程。
    """
    if not dept_id:
        return None

    url = f"{BASE_URL}/topapi/v2/department/get"
    params = {"access_token": access_token}
    payload = {"dept_id": dept_id}

    try:
        async with httpx.AsyncClient(trust_env=False) as client:
            resp = await client.post(url, params=params, json=payload, timeout=5.0)
        data: Dict[str, Any] = resp.json()
        if data.get("errcode") != 0:
            logger.warning("DingTalk department get failed: %s", data)
            return None
        result = data.get("result") or {}
        return result.get("name")
    except Exception as exc:
        logger.warning("DingTalk department get error: %s", exc)
        return None


async def get_departments_details(access_token: str, dept_ids: List[str]) -> List[Dict[str, Any]]:
    """
    根据多个部门 ID 查询部门详情，返回原始 JSON 列表。
    失败不会抛异常，仅记录日志并跳过。
    """
    results: List[Dict[str, Any]] = []
    for dept_id in dept_ids:
        url = f"{BASE_URL}/topapi/v2/department/get"
        params = {"access_token": access_token}
        # dept_id 建议传 int（钉钉接口常用数值类型），但也兼容字符串
        try:
            dept_id_payload: int | str = int(dept_id)
        except Exception:
            dept_id_payload = dept_id
        payload = {"dept_id": dept_id_payload}
        try:
            async with httpx.AsyncClient(trust_env=False) as client:
                resp = await client.post(url, params=params, json=payload, timeout=5.0)
            data: Dict[str, Any] = resp.json()
            # 不管成功失败都记录到 raw 列表，便于调试为什么查不到部门
            results.append({"dept_id": dept_id, **data})
            if data.get("errcode") != 0:
                logger.warning("DingTalk department get failed for %s: %s", dept_id, data)
        except Exception as exc:
            # 同样写入 raw 列表，避免 department_details_raw 为空导致误判
            results.append({"dept_id": dept_id, "error": str(exc), "type": type(exc).__name__})
            logger.warning("DingTalk department get error for %s: %s", dept_id, exc)
    # 更新调试缓存
    LAST_DINGTALK_DEBUG["department_details_raw"] = results
    return results


async def build_department_full_path(access_token: str, dept_id: str) -> str:
    """
    递归查询 parent_id 拼出部门全路径（尽力而为，不保证一定成功）。
    使用 topapi/v2/department/get，最多向上 10 层防止死循环。
    """
    parts: List[str] = []
    current = dept_id
    seen: set[str] = set()
    for _ in range(10):
        if not current or current in seen:
            break
        seen.add(current)
        url = f"{BASE_URL}/topapi/v2/department/get"
        params = {"access_token": access_token}
        try:
            current_payload: int | str
            try:
                current_payload = int(current)
            except Exception:
                current_payload = current
            payload = {"dept_id": current_payload}
            async with httpx.AsyncClient(trust_env=False) as client:
                resp = await client.post(url, params=params, json=payload, timeout=5.0)
            data: Dict[str, Any] = resp.json()
            if data.get("errcode") != 0:
                break
            res = data.get("result") or {}
            name = res.get("name")
            if name:
                parts.append(str(name))
            parent_id = res.get("parent_id") or res.get("parentId")
            if parent_id in (None, 0, "0", 1, "1"):
                break
            current = str(parent_id)
        except Exception:
            break
    # 反转为从根到叶，并用“-”拼接：上级-下级
    parts.reverse()
    return "-".join(parts)


async def get_user_detail(userid: str) -> Dict[str, Any]:
    """
    通过 userid 获取用户详情。
    使用 topapi/v2/user/get 接口，并对手机号做脱敏日志。
    """
    if not userid:
        raise ValueError("userid is empty")

    access_token = await get_access_token()
    logger.info("DingTalk access_token acquired for user detail")

    url = f"{BASE_URL}/topapi/v2/user/get"
    params = {"access_token": access_token}
    payload = {"userid": userid}

    logger.info("Requesting DingTalk user detail, url=%s, userid=%s", url, userid)

    async with httpx.AsyncClient(trust_env=False) as client:
        resp = await client.post(url, params=params, json=payload, timeout=5.0)
    data: Dict[str, Any] = resp.json()

    if data.get("errcode") != 0:
        logger.error(
            "DingTalk user detail error: errcode=%s, errmsg=%s, raw=%s",
            data.get("errcode"),
            data.get("errmsg"),
            data,
        )
        raise RuntimeError(f"DingTalk get user detail failed: {data}")

    result: Dict[str, Any] = data.get("result") or {}

    # 打印脱敏后的详情，便于排查真实字段名，并缓存原始 user_detail
    masked = dict(result)
    mobile = masked.get("mobile")
    if isinstance(mobile, str) and len(mobile) >= 7:
        masked["mobile"] = f"{mobile[:3]}****{mobile[-2:]}"
    logger.info("DingTalk user detail result (masked mobile): %s", masked)
    LAST_DINGTALK_DEBUG["user_detail_raw"] = masked

    # 解析部门 ID 列表与首部门 ID
    dept_ids_raw = None
    for key in ("dept_id_list", "deptIdList", "departmentIds", "dept_ids", "deptIds"):
        if key in result and result.get(key):
            dept_ids_raw = result.get(key)
            break
    dept_ids: List[str] = []
    if isinstance(dept_ids_raw, list):
        dept_ids = [str(x) for x in dept_ids_raw if x]

    # 兼容单个 dept_id / deptId
    for key in ("dept_id", "deptId"):
        if result.get(key):
            dept_ids.append(str(result.get(key)))
            break

    # 去重
    if dept_ids:
        seen: set[str] = set()
        dept_ids = [x for x in dept_ids if not (x in seen or seen.add(x))]

    if dept_ids:
        result["department_ids"] = dept_ids
        first_dept_id = dept_ids[0]
        result["department_id_first"] = first_dept_id
        # 查询所有部门详情以获得名称列表（用于调试 & 聚合）
        dept_detail_list = await get_departments_details(access_token, dept_ids)
        names: List[str] = []
        full_paths: List[str] = []
        for d in dept_detail_list:
            res = d.get("result") or {}
            name = res.get("name")
            if name:
                names.append(str(name))
            # 尝试拼 full path（尽力而为，失败则跳过）
            did = str(d.get("dept_id") or res.get("dept_id") or res.get("deptId") or "")
            if did:
                path = await build_department_full_path(access_token, did)
                if path:
                    full_paths.append(path)
        if names and "department_names" not in result:
            result["department_names"] = names
        # 兼容旧逻辑的单个 department_name
        if names and "department_name" not in result:
            result["department_name"] = names[0]
        if full_paths and "department_full_paths" not in result:
            result["department_full_paths"] = full_paths
    else:
        # 若没有部门信息，清空部门缓存列表
        LAST_DINGTALK_DEBUG["department_details_raw"] = []

    return result


import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 明确 backend 目录与 .env 路径（相对 config.py: app/core/config.py -> parents[2] = backend）
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_ENV_FILE = _BACKEND_DIR / ".env"


def _load_env_file() -> None:
    """在 Settings 实例化前加载 backend/.env：兼容 utf-8-sig(BOM)，并规范化键名（去除首尾空格）。"""
    if not _ENV_FILE.is_file():
        return
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            raw = _ENV_FILE.read_text(encoding=encoding)
            break
        except Exception:
            continue
    else:
        return
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            os.environ[key] = value
    # 规范化：若存在带空格的键，以去除空格后的键写入，避免 .env 中键名有隐藏空格
    for k in list(os.environ.keys()):
        if k != k.strip():
            os.environ[k.strip()] = os.environ[k]
            del os.environ[k]


_load_env_file()


class Settings(BaseSettings):
    app_name: str = "行政一码通"
    api_v1_prefix: str = Field(default="/api/v1", min_length=2)

    @field_validator("api_v1_prefix", mode="before")
    @classmethod
    def _normalize_api_v1_prefix(cls, v: object) -> str:
        """避免 .env 写成空串导致所有 v1 路由退化成 /uniform/...，访问 /api/v1/... 全部 404。"""
        if v is None:
            return "/api/v1"
        s = str(v).strip()
        if not s:
            return "/api/v1"
        if not s.startswith("/"):
            s = "/" + s
        s = s.rstrip("/")
        return s if s else "/api/v1"

    # JWT（.env 中变量名：JWT_SECRET）
    jwt_secret: str = "change_me"
    access_token_expire_minutes: int = 60

    # Database
    database_url: str | None = None
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "admin_one_code"
    postgres_user: str = "admin_one_code"
    postgres_password: str = "password"

    # DingTalk（.env 中变量名：DINGTALK_APP_KEY、DINGTALK_APP_SECRET）
    dingtalk_app_key: str | None = None
    dingtalk_app_secret: str | None = None
    # 领用登记提交成功后发送工作通知（可选，不配置则不发送）
    dingtalk_agent_id: int | None = None
    # 接收领用提醒的钉钉 userid（多人用英文逗号分隔）
    dingtalk_issue_notify_userid: str | None = None
    # 维修工单提交后工作通知接收人（兼容旧配置：不分渠道）
    dingtalk_repair_notify_userid: str | None = None
    # 维修工单提交后工作通知接收人（按渠道拆分）
    dingtalk_repair_notify_userid_it: str | None = None
    dingtalk_repair_notify_userid_daily: str | None = None
    # 工衣领用默认通知人（仅工衣；多人逗号分隔）。优先于 dingtalk_uniform_issue_notify_userid。
    dingtalk_uniform_default_notify_userid: str | None = None
    # 工衣领用通知人（兼容旧配置；未设 DINGTALK_UNIFORM_DEFAULT_NOTIFY_USERID 时使用）
    dingtalk_uniform_issue_notify_userid: str | None = "01120121481926268387"

    # 运行环境（.env 中变量名：ENVIRONMENT）
    environment: str = "development"
    # 联调：非 development 时仍允许办公统计类调试接口（.env：DEV_OFFICE_DEBUG_ENABLED=true）
    dev_office_debug_enabled: bool = False
    # 默认关闭本地开发登录接口（/api/v1/auth/dev-login）
    allow_dev_login: bool = False

    @property
    def database_url_async(self) -> str:
        """优先使用 .env 中的 DATABASE_URL；未配置时使用 SQLite 兜底。"""
        if self.database_url and self.database_url.strip():
            return self.database_url.strip()
        db_path = _BACKEND_DIR / "admin_yimatong.db"
        return f"sqlite+aiosqlite:///{db_path.as_posix()}"

    @property
    def is_sqlite(self) -> bool:
        return "sqlite" in self.database_url_async

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8-sig",
        extra="ignore",
    )


def get_env_file_path() -> str:
    """返回当前 config 使用的 env_file 路径，用于启动日志。"""
    return str(_ENV_FILE)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def log_config_loading() -> None:
    """应用启动时调用：打印 .env 实际加载排查信息（不打印敏感值）。"""
    import logging
    logger = logging.getLogger(__name__)
    cwd = os.getcwd()
    env_path = get_env_file_path()
    env_exists = Path(env_path).is_file()
    os_has_key = "DINGTALK_APP_KEY" in os.environ
    os_has_secret = "DINGTALK_APP_SECRET" in os.environ
    os_has_jwt = "JWT_SECRET" in os.environ
    s = get_settings()
    logger.info("env_load: api_v1_prefix=%s", s.api_v1_prefix)
    sk = s.dingtalk_app_key
    ss = s.dingtalk_app_secret
    sj = s.jwt_secret
    settings_key_empty = not (sk and str(sk).strip())
    settings_secret_empty = not (ss and str(ss).strip())
    settings_jwt_empty = not (sj and str(sj).strip())
    logger.info(
        "env_load: cwd=%s | env_file=%s | env_file_exists=%s | "
        "os_has_DINGTALK_APP_KEY=%s | os_has_DINGTALK_APP_SECRET=%s | os_has_JWT_SECRET=%s | "
        "settings_dingtalk_app_key_empty=%s | settings_dingtalk_app_secret_empty=%s | settings_jwt_secret_empty=%s",
        cwd,
        env_path,
        env_exists,
        os_has_key,
        os_has_secret,
        os_has_jwt,
        settings_key_empty,
        settings_secret_empty,
        settings_jwt_empty,
    )


def get_env_keys_debug() -> dict:
    """供 GET /api/v1/debug/env-keys 使用：cwd、env_file、存在与否、os 与 settings 三键是否非空。"""
    cwd = os.getcwd()
    env_path = get_env_file_path()
    env_exists = Path(env_path).is_file()
    s = get_settings()
    return {
        "cwd": cwd,
        "env_file": env_path,
        "env_file_exists": env_exists,
        "os_has_DINGTALK_APP_KEY": "DINGTALK_APP_KEY" in os.environ,
        "os_has_DINGTALK_APP_SECRET": "DINGTALK_APP_SECRET" in os.environ,
        "os_has_JWT_SECRET": "JWT_SECRET" in os.environ,
        "settings_has_app_key": bool(s.dingtalk_app_key and str(s.dingtalk_app_key).strip()),
        "settings_has_app_secret": bool(s.dingtalk_app_secret and str(s.dingtalk_app_secret).strip()),
        "settings_has_jwt_secret": bool(s.jwt_secret and str(s.jwt_secret).strip()),
    }


def get_env_preview() -> dict:
    """供 GET /api/v1/debug/env-preview 使用：仅前3位+长度，不返回完整 secret。"""
    s = get_settings()
    def preview(val: str | None) -> str | None:
        if not val or not str(val).strip():
            return None
        t = str(val).strip()
        return f"{t[:3]}*** (len={len(t)})"
    return {
        "app_key_preview": preview(s.dingtalk_app_key),
        "app_secret_preview": preview(s.dingtalk_app_secret),
        "jwt_secret_preview": preview(s.jwt_secret),
    }


class TokenPayload(BaseModel):
    sub: str


import logging

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.base import Base
from app.services.role_service import ensure_default_roles


logger = logging.getLogger(__name__)
settings = get_settings()

# SQLite + aiosqlite 需关闭 check_same_thread，否则 async 下易报错
_connect_args = {}
if settings.is_sqlite:
    _connect_args["timeout"] = 60

engine = create_async_engine(
    settings.database_url_async,
    echo=False,
    connect_args=_connect_args if _connect_args else {},
)

if settings.is_sqlite:
    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record):
        # WAL + busy_timeout 可明显降低并发请求下的 "database is locked"
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=60000")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def _migrate_fire_equipments_component_key(conn) -> None:
    """
    旧表仅有 marker_name 唯一约束；消火栓需同一 marker 下多子项。
    补 component_key 列并改为 UNIQUE(marker_name, component_key)。
    """
    try:
        r = await conn.exec_driver_sql("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fire_equipments'")
        if not r.fetchone():
            return
        cols = await conn.exec_driver_sql("PRAGMA table_info(fire_equipments)")
        names = {row[1] for row in cols.fetchall()}
        if "component_key" in names:
            return
        await conn.exec_driver_sql(
            """
            CREATE TABLE fire_equipments_new (
                id INTEGER NOT NULL,
                name VARCHAR(128) NOT NULL,
                equipment_type VARCHAR(32) NOT NULL,
                marker_name VARCHAR(128) NOT NULL,
                component_key VARCHAR(32) NOT NULL DEFAULT '',
                location VARCHAR(255) NOT NULL,
                production_date DATE NOT NULL,
                warranty_until DATE NOT NULL,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                PRIMARY KEY (id),
                CONSTRAINT uq_fire_equipments_marker_component UNIQUE (marker_name, component_key)
            )
            """
        )
        await conn.exec_driver_sql(
            """
            INSERT INTO fire_equipments_new (id, name, equipment_type, marker_name, component_key, location, production_date, warranty_until, created_at, updated_at)
            SELECT id, name, equipment_type, marker_name, '', location, production_date, warranty_until, created_at, updated_at
            FROM fire_equipments
            """
        )
        await conn.exec_driver_sql(
            """
            UPDATE fire_equipments_new
            SET component_key = '软管盘'
            WHERE equipment_type = '消防栓' AND IFNULL(component_key, '') = ''
            """
        )
        await conn.exec_driver_sql("DROP TABLE fire_equipments")
        await conn.exec_driver_sql("ALTER TABLE fire_equipments_new RENAME TO fire_equipments")
        await conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_fire_equipments_marker_name ON fire_equipments (marker_name)")
        await conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_fire_equipments_equipment_type ON fire_equipments (equipment_type)"
        )
        logger.warning(
            "SQLite fire_equipments 已迁移：增加 component_key，唯一约束改为 (marker_name, component_key)；"
            "原消火栓单条空子项已归入「软管盘」。"
        )
    except Exception as exc:
        logger.warning("迁移 fire_equipments 表结构失败（忽略）：%s", exc)


async def _migrate_fire_equipments_warranty_nullable(conn) -> None:
    """旧表 warranty_until 为 NOT NULL；软管盘可不填质保，需改为可空。"""
    try:
        r = await conn.exec_driver_sql("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fire_equipments'")
        if not r.fetchone():
            return
        cols = await conn.exec_driver_sql("PRAGMA table_info(fire_equipments)")
        w_notnull: int | None = None
        for row in cols.fetchall():
            if row[1] == "warranty_until":
                w_notnull = int(row[3])
                break
        if w_notnull is None or w_notnull == 0:
            return
        await conn.exec_driver_sql(
            """
            CREATE TABLE fire_equipments_wm (
                id INTEGER NOT NULL,
                name VARCHAR(128) NOT NULL,
                equipment_type VARCHAR(32) NOT NULL,
                marker_name VARCHAR(128) NOT NULL,
                component_key VARCHAR(32) NOT NULL DEFAULT '',
                location VARCHAR(255) NOT NULL,
                production_date DATE NOT NULL,
                warranty_until DATE,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                PRIMARY KEY (id),
                CONSTRAINT uq_fire_equipments_marker_component UNIQUE (marker_name, component_key)
            )
            """
        )
        await conn.exec_driver_sql(
            """
            INSERT INTO fire_equipments_wm (id, name, equipment_type, marker_name, component_key, location, production_date, warranty_until, created_at, updated_at)
            SELECT id, name, equipment_type, marker_name, component_key, location, production_date, warranty_until, created_at, updated_at
            FROM fire_equipments
            """
        )
        await conn.exec_driver_sql("DROP TABLE fire_equipments")
        await conn.exec_driver_sql("ALTER TABLE fire_equipments_wm RENAME TO fire_equipments")
        await conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_fire_equipments_marker_name ON fire_equipments (marker_name)")
        await conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_fire_equipments_equipment_type ON fire_equipments (equipment_type)"
        )
        logger.warning("SQLite fire_equipments: warranty_until 已改为可空（软管盘可不填质保）。")
    except Exception as exc:
        logger.warning("迁移 fire_equipments warranty 可空失败（忽略）：%s", exc)


async def _rename_fire_equipments_hose_to_reel(conn) -> None:
    """历史子项名「软管」改为「软管盘」。"""
    try:
        await conn.exec_driver_sql("UPDATE fire_equipments SET component_key = '软管盘' WHERE component_key = '软管'")
    except Exception as exc:
        logger.warning("重命名 fire_equipments 软管→软管盘失败（忽略）：%s", exc)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """
    开发阶段使用 metadata.create_all 自动建表。
    后续可以替换为 Alembic 迁移。

    对于 SQLite + development：
    - 不做复杂迁移：仅做“补列 + 回填”以兼容旧表结构，不需要删除 db。
      例如旧表列名为 dingtalk_userid / dept_id / dept_name 时：
      - 新增 ding_userid / department_id / department_name 列并从旧列回填
      - 缺少 avatar / position 时直接新增
    """
    async with engine.begin() as conn:
        if settings.is_sqlite and settings.environment == "development":
            try:
                cols_result = await conn.exec_driver_sql("PRAGMA table_info(users)")
                cols = cols_result.fetchall()
                if cols:
                    names = {row[1] for row in cols}  # name 在 index=1
                    # 旧列存在则补新列并回填，避免 no such column 报错
                    if "dingtalk_userid" in names and "ding_userid" not in names:
                        logger.warning("SQLite users 缺少 ding_userid，将自动补列并从 dingtalk_userid 回填。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN ding_userid VARCHAR(64)")
                        await conn.exec_driver_sql("UPDATE users SET ding_userid = dingtalk_userid WHERE ding_userid IS NULL")

                    if "dept_id" in names and "department_id" not in names:
                        logger.warning("SQLite users 缺少 department_id，将自动补列并从 dept_id 回填。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN department_id VARCHAR(64)")
                        await conn.exec_driver_sql("UPDATE users SET department_id = dept_id WHERE department_id IS NULL")

                    if "dept_name" in names and "department_name" not in names:
                        logger.warning("SQLite users 缺少 department_name，将自动补列并从 dept_name 回填。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN department_name VARCHAR(128)")
                        await conn.exec_driver_sql("UPDATE users SET department_name = dept_name WHERE department_name IS NULL")

                    if "position" not in names:
                        logger.warning("SQLite users 缺少 position，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN position VARCHAR(128)")

                    if "avatar" not in names:
                        logger.warning("SQLite users 缺少 avatar，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN avatar VARCHAR(512)")

                    if "political_affiliation" not in names:
                        logger.warning("SQLite users 缺少 political_affiliation，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN political_affiliation VARCHAR(128)")

                    if "cadre" not in names:
                        logger.warning("SQLite users 缺少 cadre，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN cadre VARCHAR(64)")

                    if "internal_phone" not in names:
                        logger.warning("SQLite users 缺少 internal_phone，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE users ADD COLUMN internal_phone VARCHAR(32)")

            except Exception as exc:
                logger.warning("检测 SQLite 表结构失败（忽略）：%s", exc)

        await conn.run_sync(Base.metadata.create_all)

        if settings.is_sqlite:
            await _migrate_fire_equipments_component_key(conn)
            await _migrate_fire_equipments_warranty_nullable(conn)
            await _rename_fire_equipments_hose_to_reel(conn)

        if settings.is_sqlite and settings.environment == "development":
            try:
                cols_result = await conn.exec_driver_sql("PRAGMA table_info(office_issue_records)")
                cols = cols_result.fetchall()
                if cols:
                    names = {row[1] for row in cols}
                    if "batch_id" not in names:
                        logger.warning("SQLite office_issue_records 缺少 batch_id，将自动补列。")
                        await conn.exec_driver_sql("ALTER TABLE office_issue_records ADD COLUMN batch_id INTEGER")
            except Exception as exc:
                logger.warning("检测 office_issue_records 表结构失败（忽略）：%s", exc)

        if settings.is_sqlite:
            try:
                mt_cols = await conn.exec_driver_sql("PRAGMA table_info(maintenance_tickets)")
                mt_names = {row[1] for row in mt_cols.fetchall()}
                if mt_names and "seat_slot_key" not in mt_names:
                    logger.warning("SQLite maintenance_tickets 缺少 seat_slot_key，将自动补列。")
                    await conn.exec_driver_sql(
                        "ALTER TABLE maintenance_tickets ADD COLUMN seat_slot_key VARCHAR(128)"
                    )
                if mt_names and "channel" not in mt_names:
                    logger.warning("SQLite maintenance_tickets 缺少 channel，将自动补列。")
                    await conn.exec_driver_sql(
                        "ALTER TABLE maintenance_tickets ADD COLUMN channel VARCHAR(16) DEFAULT 'it'"
                    )
                    await conn.exec_driver_sql(
                        "UPDATE maintenance_tickets SET channel = 'it' WHERE channel IS NULL OR TRIM(channel) = ''"
                    )
                if mt_names and "rating_comment" not in mt_names:
                    logger.warning("SQLite maintenance_tickets 缺少 rating_comment，将自动补列。")
                    await conn.exec_driver_sql("ALTER TABLE maintenance_tickets ADD COLUMN rating_comment TEXT")
                if mt_names and "overdue_3d_notified_at" not in mt_names:
                    logger.warning("SQLite maintenance_tickets 缺少 overdue_3d_notified_at，将自动补列。")
                    await conn.exec_driver_sql("ALTER TABLE maintenance_tickets ADD COLUMN overdue_3d_notified_at DATETIME")
            except Exception as exc:
                logger.warning("检测 maintenance_tickets 表结构失败（忽略）：%s", exc)

            try:
                mon_cols = await conn.exec_driver_sql("PRAGMA table_info(maintenance_overdue_notify_targets)")
                mon_names = {row[1] for row in mon_cols.fetchall()}
                if mon_names and "threshold_minutes" not in mon_names:
                    logger.warning("SQLite maintenance_overdue_notify_targets 缺少 threshold_minutes，将自动补列。")
                    await conn.exec_driver_sql(
                        "ALTER TABLE maintenance_overdue_notify_targets ADD COLUMN threshold_minutes INTEGER DEFAULT 4320"
                    )
                    await conn.exec_driver_sql(
                        "UPDATE maintenance_overdue_notify_targets SET threshold_minutes = 4320 "
                        "WHERE threshold_minutes IS NULL OR threshold_minutes <= 0"
                    )
                if mon_names and "poll_interval_minutes" not in mon_names:
                    logger.warning("SQLite maintenance_overdue_notify_targets 缺少 poll_interval_minutes，将自动补列。")
                    await conn.exec_driver_sql(
                        "ALTER TABLE maintenance_overdue_notify_targets ADD COLUMN poll_interval_minutes INTEGER DEFAULT 10"
                    )
                    await conn.exec_driver_sql(
                        "UPDATE maintenance_overdue_notify_targets SET poll_interval_minutes = 10 "
                        "WHERE poll_interval_minutes IS NULL OR poll_interval_minutes <= 0"
                    )
            except Exception as exc:
                logger.warning("检测 maintenance_overdue_notify_targets 表结构失败（忽略）：%s", exc)
        else:

            def _ensure_maintenance_channel_pg(sync_conn) -> None:
                from sqlalchemy import inspect, text

                insp = inspect(sync_conn)
                if not insp.has_table("maintenance_tickets"):
                    return
                col_names = {c["name"] for c in insp.get_columns("maintenance_tickets")}
                if "channel" in col_names:
                    return
                sync_conn.execute(
                    text("ALTER TABLE maintenance_tickets ADD COLUMN channel VARCHAR(16) NOT NULL DEFAULT 'it'")
                )

            try:
                await conn.run_sync(_ensure_maintenance_channel_pg)
            except Exception as exc:
                logger.warning("补列 maintenance_tickets.channel 失败（忽略）：%s", exc)

            def _ensure_maintenance_rating_comment_pg(sync_conn) -> None:
                from sqlalchemy import inspect, text

                insp = inspect(sync_conn)
                if not insp.has_table("maintenance_tickets"):
                    return
                col_names = {c["name"] for c in insp.get_columns("maintenance_tickets")}
                if "rating_comment" in col_names:
                    return
                sync_conn.execute(text("ALTER TABLE maintenance_tickets ADD COLUMN rating_comment TEXT"))

            try:
                await conn.run_sync(_ensure_maintenance_rating_comment_pg)
            except Exception as exc:
                logger.warning("补列 maintenance_tickets.rating_comment 失败（忽略）：%s", exc)

            def _ensure_maintenance_overdue_3d_notified_at_pg(sync_conn) -> None:
                from sqlalchemy import inspect, text

                insp = inspect(sync_conn)
                if not insp.has_table("maintenance_tickets"):
                    return
                col_names = {c["name"] for c in insp.get_columns("maintenance_tickets")}
                if "overdue_3d_notified_at" in col_names:
                    return
                sync_conn.execute(text("ALTER TABLE maintenance_tickets ADD COLUMN overdue_3d_notified_at TIMESTAMP NULL"))

            try:
                await conn.run_sync(_ensure_maintenance_overdue_3d_notified_at_pg)
            except Exception as exc:
                logger.warning("补列 maintenance_tickets.overdue_3d_notified_at 失败（忽略）：%s", exc)

            def _ensure_maintenance_overdue_notify_target_pg(sync_conn) -> None:
                from sqlalchemy import inspect, text

                insp = inspect(sync_conn)
                if not insp.has_table("maintenance_overdue_notify_targets"):
                    return
                col_names = {c["name"] for c in insp.get_columns("maintenance_overdue_notify_targets")}
                if "threshold_minutes" not in col_names:
                    sync_conn.execute(
                        text(
                            "ALTER TABLE maintenance_overdue_notify_targets "
                            "ADD COLUMN threshold_minutes INTEGER NOT NULL DEFAULT 4320"
                        )
                    )
                if "poll_interval_minutes" not in col_names:
                    sync_conn.execute(
                        text(
                            "ALTER TABLE maintenance_overdue_notify_targets "
                            "ADD COLUMN poll_interval_minutes INTEGER NOT NULL DEFAULT 10"
                        )
                    )
                sync_conn.execute(
                    text(
                        "UPDATE maintenance_overdue_notify_targets SET threshold_minutes = 4320 "
                        "WHERE threshold_minutes IS NULL OR threshold_minutes <= 0"
                    )
                )
                sync_conn.execute(
                    text(
                        "UPDATE maintenance_overdue_notify_targets SET poll_interval_minutes = 10 "
                        "WHERE poll_interval_minutes IS NULL OR poll_interval_minutes <= 0"
                    )
                )

            try:
                await conn.run_sync(_ensure_maintenance_overdue_notify_target_pg)
            except Exception as exc:
                logger.warning("补列 maintenance_overdue_notify_targets.* 失败（忽略）：%s", exc)

    async with AsyncSessionLocal() as session:
        await ensure_default_roles(session)


from datetime import datetime

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.office_item import OfficeItem
from app.models.system_message import SystemMessage

MESSAGE_TYPE_LOW_STOCK = "low_stock"
RELATED_TYPE_LOW_STOCK = "low_stock"


async def create_low_stock_message_if_not_exists(
    db: AsyncSession,
    *,
    receiver_user_id: int,
    item_id: int,
    item_name: str,
    unit: str,
    current_stock: float,
    safety_stock: float,
    model: str | None = None,
) -> SystemMessage | None:
    """为管理员创建低库存预警消息，若已存在则返回现有消息。"""
    stmt = select(SystemMessage).where(
        SystemMessage.receiver_user_id == receiver_user_id,
        SystemMessage.related_type == RELATED_TYPE_LOW_STOCK,
        SystemMessage.related_id == item_id,
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing

    model_str = f" / {model}" if model else ""
    content = (
        f"物品：{item_name}{model_str}\n"
        f"单位：{unit}\n"
        f"当前库存：{current_stock}\n"
        f"安全库存：{safety_stock}\n"
        f"需紧急采购补货。"
    )
    message = SystemMessage(
        receiver_user_id=receiver_user_id,
        title=f"【低库存预警】{item_name} 需紧急采购",
        content=content,
        message_type=MESSAGE_TYPE_LOW_STOCK,
        related_type=RELATED_TYPE_LOW_STOCK,
        related_id=item_id,
        warning_record_id=None,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def delete_low_stock_messages_for_item(db: AsyncSession, item_id: int) -> int:
    """补货后删除该物品的低库存消息。返回删除数量。"""
    stmt = delete(SystemMessage).where(
        SystemMessage.related_type == RELATED_TYPE_LOW_STOCK,
        SystemMessage.related_id == item_id,
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0


async def purge_orphan_low_stock_messages(db: AsyncSession, *, commit: bool = True) -> int:
    """删除低库存类消息中关联物品已不在物品表中的记录（含 related_id 为空）。"""
    existing_result = await db.execute(select(OfficeItem.id))
    existing_ids = {int(i) for i in existing_result.scalars().all()}
    if not existing_ids:
        stmt = delete(SystemMessage).where(SystemMessage.related_type == RELATED_TYPE_LOW_STOCK)
    else:
        stmt = delete(SystemMessage).where(
            SystemMessage.related_type == RELATED_TYPE_LOW_STOCK,
            or_(
                SystemMessage.related_id.is_(None),
                SystemMessage.related_id.notin_(existing_ids),
            ),
        )
    result = await db.execute(stmt)
    if commit:
        await db.commit()
    return result.rowcount or 0


async def create_system_message(
    db: AsyncSession,
    *,
    receiver_user_id: int,
    title: str,
    content: str,
    message_type: str = "system",
    related_type: str | None = None,
    related_id: int | None = None,
    warning_record_id: int | None = None,
) -> SystemMessage:
    if warning_record_id is not None:
        stmt = select(SystemMessage).where(
            SystemMessage.warning_record_id == warning_record_id,
            SystemMessage.receiver_user_id == receiver_user_id,
        )
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing is not None:
            return existing

    message = SystemMessage(
        receiver_user_id=receiver_user_id,
        title=title,
        content=content,
        message_type=message_type,
        related_type=related_type,
        related_id=related_id,
        warning_record_id=warning_record_id,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def list_messages_for_user(db: AsyncSession, user_id: int) -> list[SystemMessage]:
    stmt = (
        select(SystemMessage)
        .where(SystemMessage.receiver_user_id == user_id)
        .order_by(SystemMessage.is_read.asc(), SystemMessage.created_at.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def mark_message_as_read(db: AsyncSession, message_id: int, user_id: int) -> SystemMessage | None:
    stmt = select(SystemMessage).where(
        SystemMessage.id == message_id,
        SystemMessage.receiver_user_id == user_id,
    )
    result = await db.execute(stmt)
    message = result.scalar_one_or_none()
    if message is None:
        return None
    if not message.is_read:
        message.is_read = True
        from app.utils.china_time import now_cn_naive
        message.read_at = now_cn_naive()
        await db.commit()
        await db.refresh(message)
    return message

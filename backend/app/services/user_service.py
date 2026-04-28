from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_user_by_ding_userid(db: AsyncSession, ding_userid: str) -> User | None:
    stmt = select(User).where(User.ding_userid == ding_userid)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def upsert_user_from_dingtalk(
    db: AsyncSession,
    ding_userid: str,
    name: str | None,
    mobile: str | None,
    avatar: str | None,
    department_id: str | None,
    department_name: str | None,
    position: str | None,
    political_affiliation: str | None = None,
    cadre: str | None = None,
    internal_phone: str | None = None,
) -> User:
    """
    根据钉钉返回信息创建或更新本地用户。
    - 若用户不存在则创建
    - 若已存在则同步更新姓名、部门、职位、手机号等
    """
    stmt = select(User).where(User.ding_userid == ding_userid)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            ding_userid=ding_userid,
            name=name or ding_userid,
            mobile=mobile,
            avatar=avatar,
            department_id=department_id,
            department_name=department_name,
            position=position,
            political_affiliation=political_affiliation,
            cadre=cadre,
            internal_phone=internal_phone,
        )
        db.add(user)
    else:
        user.name = name or user.name
        user.mobile = mobile or user.mobile
        user.avatar = avatar or user.avatar
        user.department_id = department_id or user.department_id
        user.department_name = department_name or user.department_name
        user.position = position or user.position
        user.political_affiliation = political_affiliation or user.political_affiliation
        user.cadre = cadre or user.cadre
        user.internal_phone = internal_phone or user.internal_phone

    await db.commit()
    await db.refresh(user)
    return user


async def get_or_create_user_by_username(db: AsyncSession, username: str) -> User:
    """
    开发环境专用：保留一个简单的本地账号登录，仍然以 ding_userid 标识用户。
    """
    dev_ding_userid = f"dev-{username}"
    stmt = select(User).where(User.ding_userid == dev_ding_userid)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        user = User(ding_userid=dev_ding_userid, name=username)
        db.add(user)
        await db.commit()
        await db.refresh(user)
    return user


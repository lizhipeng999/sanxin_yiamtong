from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.role import Role
from app.models.user import User
from app.models.user_role import UserRole
from app.schemas.rbac import UserRoleUserOut


DEFAULT_ROLES = {
    "employee": "普通员工",
    "office_admin": "行政管理员",
    "system_admin": "系统管理员",
}


async def ensure_default_roles(db: AsyncSession) -> None:
    result = await db.execute(select(Role))
    existing = {role.code for role in result.scalars().all()}
    changed = False
    for code, name in DEFAULT_ROLES.items():
        if code not in existing:
            db.add(Role(code=code, name=name))
            changed = True
    if changed:
        await db.commit()


async def get_role_by_code(db: AsyncSession, role_code: str) -> Role | None:
    result = await db.execute(select(Role).where(Role.code == role_code))
    return result.scalar_one_or_none()


async def get_user_role_codes(db: AsyncSession, user_id: int) -> list[str]:
    stmt = (
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def user_has_any_role(db: AsyncSession, user_id: int, role_codes: list[str]) -> bool:
    if not role_codes:
        return False
    stmt = (
        select(func.count())
        .select_from(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id == user_id, Role.code.in_(role_codes))
    )
    result = await db.execute(stmt)
    return (result.scalar() or 0) > 0


async def count_users_with_role(db: AsyncSession, role_code: str) -> int:
    stmt = (
        select(func.count())
        .select_from(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.code == role_code)
    )
    result = await db.execute(stmt)
    return int(result.scalar() or 0)


async def assign_role_to_user(db: AsyncSession, user_id: int, role_code: str) -> None:
    role = await get_role_by_code(db, role_code)
    if role is None:
        raise ValueError(f"role not found: {role_code}")

    stmt = select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
    result = await db.execute(stmt)
    exists = result.scalar_one_or_none()
    if exists is not None:
        return

    db.add(UserRole(user_id=user_id, role_id=role.id))
    await db.commit()


async def remove_role_from_user(db: AsyncSession, user_id: int, role_code: str) -> None:
    role = await get_role_by_code(db, role_code)
    if role is None:
        return
    stmt = select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
    result = await db.execute(stmt)
    user_role = result.scalar_one_or_none()
    if user_role is None:
        return
    await db.delete(user_role)
    await db.commit()


async def remove_roles_from_user_if_exist(db: AsyncSession, user_id: int, role_codes: list[str]) -> list[str]:
    """移除用户指定角色，返回成功移除的角色列表。"""
    revoked = []
    for code in role_codes:
        role = await get_role_by_code(db, code)
        if role is None:
            continue
        stmt = select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id)
        result = await db.execute(stmt)
        user_role = result.scalar_one_or_none()
        if user_role is not None:
            await db.delete(user_role)
            revoked.append(code)
    if revoked:
        await db.commit()
    return revoked


async def list_users_with_roles(db: AsyncSession) -> list[UserRoleUserOut]:
    stmt = (
        select(
            User.id,
            User.ding_userid,
            User.name,
            User.department_id,
            User.department_name,
            Role.code,
        )
        .select_from(User)
        .outerjoin(UserRole, UserRole.user_id == User.id)
        .outerjoin(Role, Role.id == UserRole.role_id)
        .order_by(User.id.asc())
    )
    result = await db.execute(stmt)
    role_map: dict[int, UserRoleUserOut] = {}
    for user_id, ding_userid, name, department_id, department_name, role_code in result.all():
        if user_id not in role_map:
            role_map[user_id] = UserRoleUserOut(
                user_id=user_id,
                ding_userid=ding_userid,
                name=name,
                department_id=department_id,
                department_name=department_name,
                roles=[],
            )
        if role_code:
            role_map[user_id].roles.append(role_code)
    return list(role_map.values())


async def list_roles(db: AsyncSession) -> list[Role]:
    result = await db.execute(select(Role).order_by(Role.id.asc()))
    return list(result.scalars().all())

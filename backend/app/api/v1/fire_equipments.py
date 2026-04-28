from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_roles
from app.models.fire_equipment import FireEquipment
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.fire_equipment import FireEquipmentCreate, FireEquipmentOut, FireEquipmentUpdate

router = APIRouter(prefix="/fire-equipments", tags=["Fire equipments / 灭火用具"])

_fire_equipment_editor = require_roles("office_admin", "system_admin")
_ALLOWED_EQUIPMENT_TYPES = {"灭火器", "消防栓"}
_HYDRANT_COMPONENT_KEYS = frozenset({"软管盘", "水管", "灭火器1", "灭火器2", "灭火器3"})


def _validate_equipment_type(equipment_type: str) -> str:
    t = equipment_type.strip()
    if t not in _ALLOWED_EQUIPMENT_TYPES:
        raise HTTPException(status_code=400, detail="equipment_type 仅支持：灭火器、消防栓")
    return t


def _normalize_component_key(equipment_type: str, component_key: str | None) -> str:
    ck = (component_key or "").strip()
    if equipment_type == "灭火器":
        if ck != "":
            raise HTTPException(status_code=400, detail="灭火器仅支持整件录入，component_key 须为空")
        return ""
    if equipment_type == "消防栓":
        if ck not in _HYDRANT_COMPONENT_KEYS:
            raise HTTPException(
                status_code=400,
                detail="消防栓子项 component_key 须为：软管盘、水管、灭火器1、灭火器2、灭火器3",
            )
        return ck
    return ck


@router.get("", response_model=ApiResponse[list[FireEquipmentOut]])
async def list_fire_equipments(
    marker_names: list[str] | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(get_current_user),
) -> ApiResponse[list[FireEquipmentOut]]:
    stmt = select(FireEquipment).order_by(FireEquipment.marker_name.asc(), FireEquipment.component_key.asc(), FireEquipment.id.asc())
    if marker_names:
        keys = [k.strip() for k in marker_names if k and k.strip()]
        if keys:
            stmt = stmt.where(FireEquipment.marker_name.in_(keys))
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return ApiResponse(success=True, message="ok", data=[FireEquipmentOut.model_validate(r) for r in rows])


@router.post("", response_model=ApiResponse[FireEquipmentOut])
async def create_fire_equipment(
    payload: FireEquipmentCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_fire_equipment_editor),
) -> ApiResponse[FireEquipmentOut]:
    equipment_type = _validate_equipment_type(payload.equipment_type)
    component_key = _normalize_component_key(equipment_type, payload.component_key)
    marker_name = payload.marker_name.strip()
    exists = await db.execute(
        select(FireEquipment).where(
            FireEquipment.marker_name == marker_name,
            FireEquipment.component_key == component_key,
        )
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=400, detail="该 marker_name 与 component_key 组合已存在")

    row = FireEquipment(
        name=payload.name.strip(),
        equipment_type=equipment_type,
        marker_name=marker_name,
        component_key=component_key,
        location=payload.location.strip(),
        production_date=payload.production_date,
        warranty_until=payload.warranty_until,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return ApiResponse(success=True, message="ok", data=FireEquipmentOut.model_validate(row))


@router.put("/{equipment_id}", response_model=ApiResponse[FireEquipmentOut])
async def update_fire_equipment(
    equipment_id: int,
    payload: FireEquipmentUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_fire_equipment_editor),
) -> ApiResponse[FireEquipmentOut]:
    res = await db.execute(select(FireEquipment).where(FireEquipment.id == equipment_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="记录不存在")

    equipment_type = _validate_equipment_type(payload.equipment_type)
    component_key = _normalize_component_key(equipment_type, payload.component_key)
    marker_name = payload.marker_name.strip()
    dup = await db.execute(
        select(FireEquipment).where(
            FireEquipment.marker_name == marker_name,
            FireEquipment.component_key == component_key,
            FireEquipment.id != equipment_id,
        )
    )
    if dup.scalar_one_or_none() is not None:
        raise HTTPException(status_code=400, detail="该 marker_name 与 component_key 组合已存在")

    row.name = payload.name.strip()
    row.equipment_type = equipment_type
    row.marker_name = marker_name
    row.component_key = component_key
    row.location = payload.location.strip()
    row.production_date = payload.production_date
    row.warranty_until = payload.warranty_until
    await db.commit()
    await db.refresh(row)
    return ApiResponse(success=True, message="ok", data=FireEquipmentOut.model_validate(row))


@router.delete("/by-marker/{marker_name:path}", response_model=ApiResponse[dict])
async def delete_fire_equipments_by_marker(
    marker_name: str,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_fire_equipment_editor),
) -> ApiResponse[dict]:
    """按 3D 点位清空该 marker 下全部台账行（消火栓多子项一次清空）。"""
    key = marker_name.strip()
    if not key:
        raise HTTPException(status_code=400, detail="marker_name 无效")
    res = await db.execute(delete(FireEquipment).where(FireEquipment.marker_name == key))
    await db.commit()
    return ApiResponse(success=True, message="ok", data={"removed_for_marker": key, "count": res.rowcount or 0})


@router.delete("/{equipment_id}", response_model=ApiResponse[dict])
async def delete_fire_equipment(
    equipment_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(_fire_equipment_editor),
) -> ApiResponse[dict]:
    res = await db.execute(select(FireEquipment).where(FireEquipment.id == equipment_id))
    row = res.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    await db.delete(row)
    await db.commit()
    return ApiResponse(success=True, message="ok", data={"removed": str(equipment_id)})

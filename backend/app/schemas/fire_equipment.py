from datetime import date, datetime

from pydantic import BaseModel, Field, model_validator

# 消火栓该子项允许质保到期为空
HYDRANT_OPTIONAL_WARRANTY_COMPONENT = "软管盘"


class FireEquipmentBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    equipment_type: str = Field(..., min_length=1, max_length=32)
    marker_name: str = Field(..., min_length=1, max_length=128)
    # 灭火器固定 ""；消防栓为 软管盘|水管|灭火器1|灭火器2|灭火器3
    component_key: str = Field(default="", max_length=32)
    location: str = Field(..., min_length=1, max_length=255)
    production_date: date
    warranty_until: date | None = None

    @model_validator(mode="after")
    def validate_warranty_required(self) -> "FireEquipmentBase":
        et = self.equipment_type.strip()
        ck = (self.component_key or "").strip()
        if et == "消防栓" and ck in (HYDRANT_OPTIONAL_WARRANTY_COMPONENT, "软管"):
            return self
        if self.warranty_until is None:
            raise ValueError("质保到期为必填（软管盘子项可不填）")
        return self


class FireEquipmentCreate(FireEquipmentBase):
    pass


class FireEquipmentUpdate(FireEquipmentBase):
    pass


class FireEquipmentOut(BaseModel):
    id: int
    name: str
    equipment_type: str
    marker_name: str
    component_key: str = ""
    location: str
    production_date: date
    warranty_until: date | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

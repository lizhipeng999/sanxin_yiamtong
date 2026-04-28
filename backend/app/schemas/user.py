from datetime import datetime

from pydantic import BaseModel, Field


class UserBase(BaseModel):
    ding_userid: str
    name: str | None = None
    mobile: str | None = None
    avatar: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    department_names: list[str] = Field(default_factory=list)
    department_full_name: str | None = None
    position: str | None = None
    political_affiliation: str | None = None
    cadre: str | None = None
    internal_phone: str | None = None


class UserCreate(UserBase):
    pass


class UserOut(UserBase):
    id: int
    created_at: datetime
    roles: list[str] = Field(default_factory=list, description="当前用户角色编码，如 office_admin")

    class Config:
        from_attributes = True


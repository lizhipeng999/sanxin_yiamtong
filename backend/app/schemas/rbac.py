from datetime import datetime

from pydantic import BaseModel


class RoleOut(BaseModel):
    id: int
    code: str
    name: str
    created_at: datetime

    class Config:
        from_attributes = True


class UserRoleAssignmentRequest(BaseModel):
    user_id: int
    role_code: str


class UserRoleUserOut(BaseModel):
    user_id: int
    ding_userid: str
    name: str | None = None
    department_id: str | None = None
    department_name: str | None = None
    roles: list[str]

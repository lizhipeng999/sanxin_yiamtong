from datetime import datetime

from pydantic import BaseModel, Field


class OfficeIssueCreate(BaseModel):
    item_id: int
    receiver_user_id: int | None = None
    receiver_department_id: str | None = None
    receiver_department_name: str | None = None
    issue_date: datetime
    quantity: float
    unit_price: float | None = None
    amount: float | None = None
    note: str | None = None


class OfficeIssueLineCreate(BaseModel):
    item_id: int
    quantity: float
    unit_price: float | None = None


class OfficeIssueBatchCreate(BaseModel):
    lines: list[OfficeIssueLineCreate]
    issue_date: datetime
    note: str | None = None


class OfficeIssueOut(BaseModel):
    id: int
    item_id: int
    receiver_user_id: int | None = None
    receiver_department_id: str | None = None
    receiver_department_name: str | None = None
    issue_date: datetime
    quantity: float
    unit_price: float
    amount: float
    note: str | None = None
    created_by_user_id: int | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class IssueNotifyRecipientOut(BaseModel):
    ding_userid: str
    name: str | None = None
    department_name: str | None = None
    position: str | None = None
    source: str = Field(description="env：来自环境变量配置；database：管理员在后台追加")


class IssueNotifyLookupOut(BaseModel):
    ding_userid: str
    name: str | None = None
    department_name: str | None = None
    position: str | None = None


class IssueNotifyAddIn(BaseModel):
    ding_userids: list[str] = Field(default_factory=list, min_length=1)

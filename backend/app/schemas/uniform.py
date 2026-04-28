from datetime import datetime

from pydantic import BaseModel, Field


class UniformStockRow(BaseModel):
    gender: str
    size: int
    style: str
    current_stock: int
    gender_label: str = ""
    style_label: str = ""


class UniformInboundLineCreate(BaseModel):
    gender: str = Field(..., description="male 或 female")
    size: int
    style: str = Field(..., description="short 短袖 或 long 长袖")
    quantity: int = Field(..., ge=1)


class UniformInboundCreate(BaseModel):
    inbound_date: datetime
    lines: list[UniformInboundLineCreate] = Field(min_length=1)


class UniformInboundLineOut(BaseModel):
    id: int
    inbound_date: datetime
    gender: str
    size: int
    style: str
    quantity: int
    created_by_user_id: int | None
    created_by_name: str | None
    created_at: datetime

    model_config = {"from_attributes": False}


class UniformIssueCreate(BaseModel):
    issue_date: datetime
    receiver_name: str = Field(..., min_length=1, max_length=128)
    receiver_department_name: str | None = None
    gender: str
    size: int
    style: str
    quantity: int = Field(..., ge=1)
    note: str | None = None


class UniformIssueLineCreate(BaseModel):
    gender: str
    size: int
    style: str
    quantity: int = Field(..., ge=1)


class UniformIssueBatchCreate(BaseModel):
    issue_date: datetime
    receiver_name: str = Field(..., min_length=1, max_length=128)
    receiver_department_name: str | None = None
    note: str | None = None
    lines: list[UniformIssueLineCreate] = Field(min_length=1)


class UniformIssueOut(BaseModel):
    id: int
    issue_date: datetime
    receiver_name: str
    receiver_department_name: str | None
    gender: str
    size: int
    style: str
    quantity: int
    created_by_user_id: int | None
    created_by_name: str | None
    note: str | None
    created_at: datetime


class UniformBatchLineCreate(BaseModel):
    gender: str
    size: int
    style: str
    quantity: int = Field(..., ge=1)


class UniformBatchOutboundCreate(BaseModel):
    outbound_date: datetime
    note: str | None = None
    lines: list[UniformBatchLineCreate] = Field(min_length=1)


class UniformBatchLineOut(BaseModel):
    gender: str
    size: int
    style: str
    quantity: int


class UniformBatchOutboundOut(BaseModel):
    id: int
    created_by_user_id: int | None
    created_by_name: str | None
    outbound_date: datetime
    note: str | None
    created_at: datetime
    lines: list[UniformBatchLineOut]


class UniformInboundBatchOut(BaseModel):
    """一次入库提交聚合（无章表时按 操作人 + 入库时间 + 提交时刻（秒） 归并）。"""

    id: int
    created_by_user_id: int | None
    created_by_name: str | None
    inbound_date: datetime
    created_at: datetime
    lines: list[UniformBatchLineOut]

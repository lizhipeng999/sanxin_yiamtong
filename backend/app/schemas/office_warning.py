from datetime import datetime

from pydantic import BaseModel


class DepartmentMonthlyStatOut(BaseModel):
    department_id: str
    department_name: str | None = None
    stat_month: str
    total_amount: float
    user_count: int
    avg_amount: float
    threshold_amount: float = 30.0
    exceeded: bool


class OfficeWarningCheckRequest(BaseModel):
    stat_month: str | None = None
    threshold_amount: float = 30.0


class OfficeWarningRecordOut(BaseModel):
    id: int
    department_id: str
    department_name: str | None = None
    stat_month: str
    warning_type: str
    total_amount: float
    user_count: int
    avg_amount: float
    threshold_amount: float
    created_at: datetime

    class Config:
        from_attributes = True

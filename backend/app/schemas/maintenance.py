from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class MaintenanceTicketCreate(BaseModel):
    floor: str = Field(..., min_length=1, max_length=128)
    seat_number: str = Field(..., min_length=1, max_length=128)
    fault_description: str = Field(..., min_length=1, max_length=8000)
    expected_repair_at: datetime
    seat_slot_key: str | None = Field(None, max_length=128)
    channel: Literal["it", "daily"] = "it"


class MaintenanceTicketComplete(BaseModel):
    handler_result: str = Field(..., min_length=1, max_length=8000)


class MaintenanceTicketRate(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    rating_comment: str | None = Field(None, max_length=2000)


class MaintenanceTicketOut(BaseModel):
    id: int
    applicant_user_id: int
    applicant_name: str
    applicant_department: str | None
    floor: str
    seat_number: str
    seat_slot_key: str | None = None
    channel: str = "it"
    fault_description: str
    expected_repair_at: datetime
    status: str
    handler_result: str | None
    handled_by_user_id: int | None
    handled_at: datetime | None
    rating: int | None
    rated_at: datetime | None
    rating_comment: str | None = None
    created_at: datetime
    updated_at: datetime | None

    class Config:
        from_attributes = True


class MaintenanceSeatOverlayItem(BaseModel):
    seat_slot_key: str
    status: str
    has_it: bool = False
    has_daily: bool = False


class MaintenanceNotifyLookupOut(BaseModel):
    ding_userid: str
    name: str | None = None
    department_name: str | None = None
    position: str | None = None


class MaintenanceNotifyRecipientOut(BaseModel):
    ding_userid: str
    name: str | None
    department_name: str | None
    position: str | None
    source: str


class MaintenanceNotifyAddIn(BaseModel):
    ding_userids: list[str] = Field(..., min_length=1)


class MaintenanceOverdueNotifyTargetOut(BaseModel):
    ding_userid: str
    name: str | None = None
    department_name: str | None = None
    position: str | None = None
    threshold_minutes: int = 4320
    poll_interval_minutes: int = 10
    source: str = "default"


class MaintenanceOverdueNotifyTargetSetIn(BaseModel):
    ding_userid: str = Field(..., min_length=1, max_length=128)
    threshold_minutes: int = Field(..., ge=1, le=10080)
    poll_interval_minutes: int = Field(..., ge=1, le=1440)

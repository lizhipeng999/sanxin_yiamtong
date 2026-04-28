from typing import Literal

from pydantic import BaseModel, Field


class MeetingRoomBookingCreate(BaseModel):
    room_id: int = Field(ge=1, le=4, description="会议室编号 1–4")
    start_at: str = Field(..., description="ISO8601 或本地 YYYY-MM-DDTHH:mm:ss，北京时间")
    end_at: str = Field(..., description="结束时间，须晚于开始且与开始同为半小时刻度")


class MeetingRoomBookingOut(BaseModel):
    id: int
    room_id: int
    room_name: str
    user_id: int | None
    borrower_name: str | None
    department_id: str | None
    department_name: str | None
    start_at: str
    end_at: str
    submitted_at: str
    status: Literal["active", "cancelled"]
    cancelled_at: str | None


class MeetingRoomDayScheduleItemOut(BaseModel):
    id: int
    borrower_name: str | None
    department_name: str | None
    start_at: str
    end_at: str
    status: Literal["active", "cancelled"]
    submitted_at: str

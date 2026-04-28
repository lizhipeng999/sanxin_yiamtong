from pydantic import BaseModel, Field


class SeatAssignBody(BaseModel):
    ding_userid: str = Field(..., min_length=1, description="users 表中的 ding_userid")


class SeatAssignResult(BaseModel):
    seat_slot_key: str
    ding_userid: str

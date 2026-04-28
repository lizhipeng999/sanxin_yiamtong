from datetime import datetime

from pydantic import BaseModel


class SystemMessageOut(BaseModel):
    id: int
    title: str
    content: str
    message_type: str
    related_type: str | None = None
    related_id: int | None = None
    warning_record_id: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime

    class Config:
        from_attributes = True

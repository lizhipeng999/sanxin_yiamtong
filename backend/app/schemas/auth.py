from pydantic import BaseModel

from app.schemas.user import UserOut


class LoginRequest(BaseModel):
    username: str


class TokenResponse(BaseModel):
    token: str
    user: UserOut


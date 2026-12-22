from pydantic import BaseModel, EmailStr, Field
class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    password: str = Field(min_length=8, max_length=128)
class LoginIn(BaseModel):
    email: EmailStr
    password: str
class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: str
    model_config = {"from_attributes": True}
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

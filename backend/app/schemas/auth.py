from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
)

from app.schemas.product import visible_name


def valid_password(value: SecretStr):
    password = value.get_secret_value()
    if (
        len(password) < 15
        or len(password.encode()) > 72
        or not password.strip()
        or "\x00" in password
    ):
        raise ValueError("Use at least 15 characters and at most 72 UTF-8 bytes")
    return value


def normalize(value: str):
    value = value.lower()
    if len(value) > 255:
        raise ValueError("Email too long")
    return value


Email = Annotated[EmailStr, AfterValidator(normalize)]
Password = Annotated[SecretStr, AfterValidator(valid_password)]
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=2,
        max_length=120,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
    AfterValidator(visible_name),
]
Phone = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^(?:\+977|0)?[1-9][0-9]{7,9}$"),
]


class RegisterIn(BaseModel):
    # Keep legacy registration compatible. Unrecognised keys never reach User.
    email: Email
    full_name: Name
    phone: Phone | None = None
    password: Password


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: Name


class ChangePassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: Password


class AddressIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    recipient: Name
    phone: Phone
    province: Name
    district: Name
    municipality: Name
    ward: int = Field(strict=True, ge=1, le=99)
    locality: Annotated[
        str,
        Field(min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$"),
        AfterValidator(visible_name),
    ]
    instructions: str = Field(default="", max_length=500, pattern=r"^[^\x00]*$")


class AddressOut(AddressIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_default: bool


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    password: SecretStr = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    phone: str | None
    role: str
    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth scheme name
    user: UserOut
